import time
import warnings
import logging
import re
import json
import csv
import os
from datetime import date, datetime, timedelta
from dateutil.relativedelta import relativedelta

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.common.exceptions import ElementClickInterceptedException, TimeoutException

from bidsinfoglobal import bigclass, functions as fn, output_json, logs, config


URL = "https://tender.nprocure.com/"
WEB_URL_NAME = "NprocureGJ_IN"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = "%d-%m-%Y %H:%M"
START_DAYS_AGO = 1
END_DAYS_AGO = 0
START_PAGE = 1

scrape_complete = False
scrape_retries = 1
date_matched_retry = 100000  # if not any threshold match after 'date_matched_retry' script auto end
global_break = False

logger = logs.Logging(SCRIPT_NAME)


class Scraper:
    def __init__(self):
        self.total_scraped = 0
        self.pages_parsed = 0
        self.logger = logger

        # Ignoring all warnings from modules
        warnings.filterwarnings("ignore", category=FutureWarning)

        # Suppress all logs below ERROR level
        logging.basicConfig(level=logging.ERROR)

        self.logger.log(f"Starting data fetching between dates {self.date_after_n_days(START_DAYS_AGO,'%d/%m/%Y')} to {self.date_after_n_days(END_DAYS_AGO,'%d/%m/%Y')}.",
                        category='INFO')
        self.json_saver = output_json.DataSaver(SCRIPT_NAME, fields=config.TD_FIELDS)

        self.main()

        # Save any unsaved data to json
        self.json_saver.save_to_json()
        self.logger.log(f"All data stored as JSON. SCRAPED {self.total_scraped} documents.",
                        category='INFO')

    def main(self, start_page=START_PAGE):
        global scrape_retries, global_break
        try:
            # Setting up the chromedriver
            try:
                self.driver = fn.init_chrome_driver(options_list=['--ignore-certificate-errors','--ignore-ssl-errors', '--headless'])  # '--headless' when script final make it headless
                self.driver.maximize_window()
                self.logger.log(message=f"Initialized chromedriver.",
                                category='INFO')
            except Exception as e:
                scrape_retries -= 1
                self.logger.log(message="Chromedriver could not be initialized. TERMINATING SCRIPT.",
                                category='CRITICAL', exception=e)
                return

            # Loading website
            try:
                if global_break == True:
                    self.logger.log(message='Fetched Data within the Published Date',
                                category='INFO')
                    self.driver.quit()
                    return
                fn.load_page(self.driver, url=URL, attempts=5)
                self.logger.log(message=f"Webpage loaded successfully.",
                                category='INFO')
            except Exception as e:
                scrape_retries -= 1
                self.logger.log(message="Page could not be loaded. TERMINATING SCRIPT.",
                                category='CRITICAL', exception=e)
                return

            self.parse_table()
        except Exception as e:
            self.logger.log(message=f"Exception while running script.",
                            category='ERROR', exception=e)
            scrape_retries -= 1

        self.driver.quit()

        if not scrape_complete and scrape_retries >= 0:
            self.main(self.pages_parsed + 1)

    def parse_table(self):
        global scrape_retries, scrape_complete, global_break
        MAX_RETRIES = 2
        row_index = 0
        retries = MAX_RETRIES
        time.sleep(3)
        
        try:
            table_rows = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_all_elements_located((By.XPATH, "//table[@id='DataTables_Table_0']/tbody/tr"))
            )
        except TimeoutException:
            self.logger.log(message="Table rows not found within timeout period.",
                           category='ERROR')
            return

        # Parsing through all rows in the current page
        while row_index < len(table_rows):
            if global_break == True:
                self.logger.log(message='Fetched Data within the Published Date',
                            category='INFO')
                return
            try:
                # Initializing tender object
                self.td = bigclass.Tenders(WEB_URL_NAME)
                self.td.data['published_date'] = fn.get_dwt()
                self.set_static_values()

                date_in_range = False
                time.sleep(1)  # reduce scraping rate

                date_in_range = self.parse_date(row=table_rows[row_index])               
                if date_in_range:
                    # Get estimated cost from main table
                    try:
                        estimated_cost_text = table_rows[row_index].find_element(
                            By.XPATH,
                            "./p[contains(normalize-space(),'Estimated Contract Value :')]"
                        ).text.strip()

                        estimated_cost = estimated_cost_text.split(':', 1)[1].strip()

                        if estimated_cost in ('', 'NA', '0.00'):
                            self.td.data['estimated_cost'] = 'Refer Documents'
                        else:
                            self.td.data['estimated_cost'] = f"INR {estimated_cost}"

                        self.logger.log(
                            message='Successfully scraped estimated_cost field.',
                            category='DEBUG'
                        )

                    except Exception as e:
                        self.td.data['estimated_cost'] = 'Refer Documents'
                        self.logger.log(
                            message='Error scraping estimated_cost field.',
                            category='ERROR',
                            exception=e
                        )


                    # Move to details page
                    details_page = self.tender_details_page(row=table_rows[row_index])
                    
                    if details_page:
                        self.get_tender_details()
                        self.clear_extra_tabs()
                        
                        # Cleaning and Storing Data
                        self.clean_data()
                        self.json_saver.update(self.td.data)
                        self.logger.log(message=f'Document data added to json.',
                                        category='INFO')

                        self.total_scraped += 1
                        self.logger.log(
                            message=f"Documents scraped in this session: {self.total_scraped}. Current Page: {self.pages_parsed + 1}",
                            category='INFO')
                
                row_index += 1
                retries = MAX_RETRIES

            except Exception as e:
                if retries == 0:
                    self.logger.log(
                        message=f"Ran out of retries. Table data isn't loading. TERMINATING SCRIPT.",
                        category='CRITICAL', exception=e)
                    return
                else:
                    self.logger.log(
                        message=f"Error occurred while parsing table (row={row_index}). Moving on to the next one.",
                        category='ERROR', exception=e)
                    retries -= 1
                    row_index += 1
                    time.sleep(3)
        
        # Moving to the next page after page has been parsed
        self.pages_parsed += 1
        self.logger.log(message=f"Pages parsed: {self.pages_parsed}",
                        category='INFO')
        if self.goto_next_page():
            self.parse_table()
            scrape_retries = 1
        else:
            scrape_complete = True

    def parse_date(self, row=None):
        global date_matched_retry, global_break
        try:
            # Extract date from the tender link text or a specific date field
            date_element = row.find_element(By.XPATH, ".//a[contains(normalize-space(),'Tender Id :')]")
            # You may need to adjust this XPath based on where the date is actually located
            # For now, using the bid submission start date logic from details page
            
            # Since date is not directly available in main table, we'll need to go to details page
            # For now, returning True and handling date check in details page
            return True
            
        except Exception as e:
            self.logger.log(message='Could not scrape original_published_date field.',
                            category='WARNING', exception=e)
            return False

    def tender_details_page(self, row=None, retries=2):
        try:
            tender_link = WebDriverWait(row, timeout=5).until(
                EC.presence_of_element_located((By.XPATH, ".//a[contains(normalize-space(),'Tender Id :')]"))
            )
            
            # Use safe click method
            click_successful = self.safe_click_element(tender_link)
            
            if not click_successful:
                self.logger.log(message=f"Failed to click element after multiple attempts", category='WARNING')
                return False
                
            # Wait for new tab to open and switch to it
            try:
                WebDriverWait(self.driver, 10).until(lambda d: len(d.window_handles) > 1)
                self.goto_tab(1)
                return True
            except TimeoutException:
                self.logger.log(message=f"New tab did not open, trying to continue on same page", category='WARNING')
                return False
                
        except Exception as e:
            if retries == 0:
                self.logger.log(
                    message=f"Ran out of retries. tender details page isn't loading.",
                    category='CRITICAL', exception=e)
                self.clear_extra_tabs()
                return False
            else:
                self.logger.log(
                    message=f"Error occurred while loading tender details page. Retries left: {retries}",
                    category='ERROR', exception=e)
                retries -= 1
                time.sleep(2)
                self.clear_extra_tabs()
                return self.tender_details_page(row=row, retries=retries)

    def get_tender_details(self):
        """Extract tender details from the details page"""
        global global_break
        
        try:
            self.td.data['tender_no'] = self.driver.find_element(By.XPATH, "//td[normalize-space()='IFB/Tender Notice No']/following-sibling::td").text.strip()
            self.logger.log(message='Successfully scraped tender_no field.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message='Error scraping tender_no field.',
                            category='ERROR', exception=e)
    
        try:
            published_date = self.driver.find_element(By.XPATH, "//td[normalize-space()='Bid Submission Start Date']/following-sibling::td").text.strip()
            self.td.data['original_published_date'] = fn.format_date(date_str=published_date, fmt_from=EXISTING_DATE_FORMAT)
            
            # Check date threshold here
            in_range = fn.is_date_within_threshold(self.td.data['original_published_date'], START_DAYS_AGO, END_DAYS_AGO)
            if in_range == -1:
                global_break = True
                self.logger.log(message=f"Published Date '{self.td.data['original_published_date']}' is older than threshold. Stopping scraping.",
                               category='INFO')
                return False
            elif in_range != 0:
                self.logger.log(message=f"Published Date '{self.td.data['original_published_date']}' is not within the given threshold")
                return False
                
            self.logger.log(message='Successfully scraped original_published_date field.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message='Error scraping original_published_date field.',
                            category='ERROR', exception=e)

        try:
            self.td.data['authority_name'] = self.driver.find_element(By.XPATH, "//td[normalize-space()='Organization Name']/following-sibling::td").text.strip()
            self.logger.log(message='Successfully scraped authority_name field.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message='Error scraping authority_name field.',
                            category='ERROR', exception=e)

        try:
            address = self.driver.find_element(By.XPATH, "//td[normalize-space()='Address']/following-sibling::td").text.strip()
            self.td.data['address'] = address + ", Gujarat, India"
            self.logger.log(message='Successfully scraped address field.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message='Error scraping address field.',
                            category='ERROR', exception=e)

        try:
            telephone_email = self.driver.find_element(By.XPATH, "//td[normalize-space()='Contact Details']/following-sibling::td").text.strip()
            if ',' in telephone_email:
                both = telephone_email.split(',')
                if fn.is_valid_email(both[0]):
                    self.td.data['email'] = both[0]
                    self.td.data['telephone'] = both[1]
                else:
                    self.td.data['email'] = both[1]
                    self.td.data['telephone'] = both[0]
            elif fn.is_valid_email(telephone_email):
                self.td.data['email'] = telephone_email
            else:
                self.td.data['telephone'] = telephone_email
            self.logger.log(message='Successfully scraped contact details.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message='Error scraping contact details.',
                            category='ERROR', exception=e)
            self.td.data['telephone'] = None
            self.td.data['email'] = None

        try:
            self.td.data['contact_person'] = self.driver.find_element(By.XPATH, "//td[normalize-space()='Officer Inviting Bids']/following-sibling::td").text.strip()
            self.logger.log(message='Successfully scraped contact_person field.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message='Error scraping contact_person field.',
                            category='ERROR', exception=e)
            self.td.data['contact_person'] = None
    
        try:
            self.td.data['tender_title'] = self.driver.find_element(By.XPATH, "//td[normalize-space()='Tender title/Name Of Project']/following-sibling::td").text.strip()
            self.logger.log(message='Successfully scraped tender_title field.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message='Error scraping tender_title field.',
                            category='ERROR', exception=e)
            self.td.data['tender_title'] = None

        try:
            self.td.data['description'] = self.driver.find_element(By.XPATH, "//td[normalize-space()='Description of Material/Name of Work']/following-sibling::td").text.strip()
            self.logger.log(message='Successfully scraped description field.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message='Error scraping description field.',
                            category='ERROR', exception=e)
            self.td.data['description'] = None

        try:
            closing_date = self.driver.find_element(By.XPATH, "//td[normalize-space()='Bid Submission Closing Date']/following-sibling::td").text.strip()
            self.td.data['closing_date'] = fn.format_date(date_str=closing_date, fmt_from=EXISTING_DATE_FORMAT)
            self.logger.log(message='Successfully scraped closing_date field.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message='Error scraping closing_date field.',
                            category='ERROR', exception=e)
            six_months_later = datetime.today() + relativedelta(months=6)
            formatted_six_months_later = six_months_later.strftime("%d-%m-%Y %H:%M")
            self.td.data['closing_date'] = fn.format_date(date_str=formatted_six_months_later, fmt_from=EXISTING_DATE_FORMAT)

        try:
            emd = self.driver.find_element(By.XPATH, "//td[normalize-space()='Bid Security/EMD/Proposal Security INR ( OFFLINE)']/following-sibling::td").text.strip()
            self.td.data['emd'] = int(emd.split("INR.")[0].replace(",", '').strip())
            self.logger.log(message='Successfully scraped emd field.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message='Error scraping emd field.',
                            category='ERROR', exception=e)
            self.td.data['emd'] = "Refer Documents"

        try:
            documents = [element.get_attribute("href") for element in self.driver.find_elements(By.XPATH, "//a[contains(normalize-space(),'.pdf')]")]
            self.td.data['documents'] = documents if documents else None
            self.logger.log(message='Successfully scraped documents field.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message='Error scraping documents field.',
                            category='ERROR', exception=e)
            self.td.data['documents'] = None

        try:
            self.td.data['uid'] = self.td.data['tender_no']
            self.logger.log(message='Successfully set uid field.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message='Error setting uid field.',
                            category='ERROR', exception=e)
            self.td.data['uid'] = None

        return True

    def goto_next_page(self):
        try:
            next_page_button = WebDriverWait(self.driver, timeout=5).until(
                EC.presence_of_element_located((By.XPATH, "//li[@class='paginate_button page-item next']/a[contains(text(),'Next')]"))
            )
            click_successful = self.safe_click_element(next_page_button)
            if click_successful:
                time.sleep(2)
                return True
            else:
                self.logger.log(message="Failed to click next page button", category='WARNING')
                return False
        except TimeoutException:
            self.logger.log(message="No more pages available or next button not found", category='INFO')
            return False
        except Exception as e:
            self.logger.log(message="Error navigating to next page", category='ERROR', exception=e)
            return False

    def safe_click_element(self, element, max_attempts=3):
        """
        Safely click an element with multiple fallback methods
        """
        for attempt in range(max_attempts):
            try:
                # Method 1: Regular click
                element.click()
                return True
            except ElementClickInterceptedException:
                try:
                    # Method 2: JavaScript click
                    self.driver.execute_script("arguments[0].click();", element)
                    return True
                except:
                    try:
                        # Method 3: ActionChains click
                        ActionChains(self.driver).move_to_element(element).click().perform()
                        return True
                    except:
                        try:
                            # Method 4: Scroll to element and click
                            self.driver.execute_script("arguments[0].scrollIntoView(true);", element)
                            time.sleep(0.5)
                            element.click()
                            return True
                        except:
                            if attempt < max_attempts - 1:
                                time.sleep(1)  # Wait before retry
                                continue
                            else:
                                return False
            except Exception as e:
                self.logger.log(message=f"Click attempt {attempt + 1} failed: {str(e)}", category='WARNING')
                if attempt < max_attempts - 1:
                    time.sleep(1)
                    continue
                else:
                    return False
        return False

    def set_static_values(self):
        # Filling in static fields
        self.td.data['tender_type'] = "Live"
        self.td.data['tender_competition'] = "Not-Specified"
        self.td.data['country'] = "India"
        self.td.data['regions'] = "South Asia, SAARC, Asia, Asia Pacific"
        self.td.data['funding_agency'] = "Self-Funded"

    def clean_data(self):
        # Cleaning data and additional formatting
        try:
            self.td.cleanup(filler='', translate_fields=[])  # Add fields to translate if needed: 'tender_title','description','authority_name','address'
            self.logger.log(message=f'Successfully cleaned and formatted document fields.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message=f'Error cleaning up the document fields.',
                            category='ERROR', exception=e)
            
    def goto_tab(self, n):
        self.driver.switch_to.window(self.driver.window_handles[n])

    def clear_extra_tabs(self):
        for tab in self.driver.window_handles[1:]:
            self.driver.switch_to.window(tab)
            self.driver.close()
        self.driver.switch_to.window(self.driver.window_handles[0])

    def date_after_n_days(self, _n_days: int, date_str: str):
        today = datetime.now()
        previous_date = today - timedelta(days=_n_days)
        formatted_date = previous_date.strftime(date_str)  # Format the date as given date_str
        return formatted_date


if __name__ == '__main__':
    try:
        Scraper()
    except Exception as e:
        logger.log(message="Error while running script.",
                   category='ERROR', exception=e)