import time
import warnings
import logging
import html
import json
import csv
import os
import pandas as pd

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.wait import WebDriverWait
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.keys import Keys
from datetime import date, datetime, timedelta
from bidsinfoglobal import bigclass, functions as fn, output_json, logs, config

# URLs Configuration
TANDER_URL = "https://eprocure.gov.in/cppp/latestactivetendersnew/mmpdata"
CORRIGENDUMS_URL = "https://eprocure.gov.in/cppp/latestactivecorrigendumsnew/cpppdata"
STATE_CORRIGENDUMS_URL = "https://eprocure.gov.in/cppp/latestactivecorrigendumsnew/mmpdata"

WEB_URL_NAME = "StateCppp"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = "%d-%b-%Y %I:%M %p"
START_DAYS_AGO = 1
END_DAYS_AGO = 0

scrape_complete = False
scrape_retries = 1
date_matched_retry = 100000
global_break = False

logger = logs.Logging(SCRIPT_NAME)


class Scraper:
    def __init__(self):
        self.total_scraped = 0
        self.pages_parsed = 0
        self.logger = logger
        self.current_data_type = "tender"  # Track what we're scraping

        # Ignoring all warnings from modules
        warnings.filterwarnings("ignore", category=FutureWarning)
        logging.basicConfig(level=logging.ERROR)

        self.logger.log(f"Starting data fetching for {self.current_data_type}.", category='INFO')
        self.json_saver = output_json.DataSaver(SCRIPT_NAME, fields=config.TD_FIELDS)

        # Main execution flow
        self.scrape_tenders()
        self.scrape_corrigendums()
        self.scrape_state_corrigendums()

        # Save any unsaved data to json
        self.json_saver.save_to_json()
        self.logger.log(f"All data stored as JSON. SCRAPED {self.total_scraped} documents total.", category='INFO')

    def scrape_tenders(self):
        """Scrape tender data"""
        self.current_data_type = "tenders"
        self.total_scraped = 0
        self.pages_parsed = 0
        global global_break
        global_break = False
        
        self.logger.log(f"Starting {self.current_data_type} data fetching.", category='INFO')
        self.main(TANDER_URL, state_find=True)
        self.logger.log(f"Completed fetching {self.current_data_type} data. Total scraped: {self.total_scraped}", category='INFO')

    def scrape_corrigendums(self):
        """Scrape central corrigendums data"""
        self.current_data_type = "central_corrigendums"
        self.total_scraped = 0
        self.pages_parsed = 0
        global global_break
        global_break = False
        
        self.logger.log(f"Starting {self.current_data_type} data fetching.", category='INFO')
        self.main(CORRIGENDUMS_URL, state_find=False)
        self.logger.log(f"Completed fetching {self.current_data_type} data. Total scraped: {self.total_scraped}", category='INFO')

    def scrape_state_corrigendums(self):
        """Scrape state corrigendums data"""
        self.current_data_type = "state_corrigendums"
        self.total_scraped = 0
        self.pages_parsed = 0
        global global_break
        global_break = False
        
        self.logger.log(f"Starting {self.current_data_type} data fetching.", category='INFO')
        self.main(STATE_CORRIGENDUMS_URL, state_find=True)
        self.logger.log(f"Completed fetching {self.current_data_type} data. Total scraped: {self.total_scraped}", category='INFO')

    def main(self, url, state_find=False):
        global scrape_retries, global_break
        try:
            # Setting up the chromedriver
            try:
                self.driver = fn.init_chrome_driver(options_list=['--headless', '--disable-gpu',
            '--no-sandbox','--disable-dev-shm-usage'])
                self.driver.maximize_window()
                self.logger.log(message=f"Initialized chromedriver.", category='INFO')
            except Exception as e:
                scrape_retries -= 1
                self.logger.log(message="Chromedriver could not be initialized. TERMINATING SCRIPT.",
                                category='CRITICAL', exception=e)
                return

            # Loading website
            try:
                if global_break:
                    self.logger.log(message='Fetched Data within the threshold date', category='INFO')
                    self.driver.quit()
                    return
                fn.load_page(self.driver, url=url, attempts=5)
                self.logger.log(message=f"Webpage loaded successfully.", category='INFO')
            except Exception as e:
                scrape_retries -= 1
                self.logger.log(message="Page could not be loaded. TERMINATING SCRIPT.",
                                category='CRITICAL', exception=e)
                self.driver.quit()
                return

            self.parse_table(state_find)
        except Exception as e:
            self.logger.log(message=f"Exception while running script.", category='ERROR', exception=e)
            scrape_retries -= 1

        self.driver.quit()

    def parse_table(self, state_find=False):
        global scrape_retries, scrape_complete, global_break
        MAX_RETRIES = 2
        row_index = 0
        retries = MAX_RETRIES
        threshold = date.today() - timedelta(START_DAYS_AGO)
        
        time.sleep(3)
        
        while not global_break:
            try:
                table_rows = WebDriverWait(self.driver, timeout=10).until(
                    EC.presence_of_all_elements_located((By.XPATH, "//table[@id='table']/tbody//tr"))
                )

                # Process each row in current page
                for row in table_rows:
                    if global_break:
                        self.logger.log(message='Fetched Data within the threshold date', category='INFO')
                        return

                    try:
                        # Initialize tender object
                        self.td = bigclass.Tenders(WEB_URL_NAME)
                        self.td.data['published_date'] = fn.get_dwt()
                        self.set_static_values()

                        # Get tender details link and title
                        page_url_element = row.find_element(By.XPATH, "./td[5]/a")
                        site_link = page_url_element.get_attribute('href')
                        
                        try:
                            title = row.find_element(By.XPATH, "./td[5]").text
                        except:
                            title = None

                        try:
                            if state_find:
                                state = row.find_element(By.XPATH, "./td[6]").text
                            else:
                                state = None
                        except:
                            state = None

                        # Open tender details in new tab
                        ActionChains(self.driver).key_down(Keys.CONTROL).click(page_url_element).key_up(Keys.CONTROL).perform()
                        self.driver.switch_to.window(self.driver.window_handles[1])
                        self.driver.implicitly_wait(5)

                        # Extract tender data
                        date_in_range = self.get_tender_data(state=state, tender_title=title)
                        
                        if not date_in_range:
                            # Check if date is older than threshold
                            if (self.td.data['original_published_date'] is not None and 
                                datetime.strptime(self.td.data['original_published_date'], '%Y/%m/%d %H:%M:%S').date() < threshold):
                                self.logger.log(message=f"Time delta match - stopping scrape", category='INFO')
                                self.close_current_tab()
                                global_break = True
                                break
                            else:
                                self.close_current_tab()
                                continue

                        # Clean and store data
                        self.clean_data()
                        self.json_saver.update(self.td.data)
                        self.logger.log(message=f'Document data added to json.', category='INFO')
                        
                        self.total_scraped += 1
                        self.logger.log(message=f"Documents scraped: {self.total_scraped}. Current Page: {self.pages_parsed + 1}", category='INFO')
                        
                        self.close_current_tab()

                    except Exception as e:
                        self.logger.log(message=f"Error processing row: {str(e)}", category='ERROR', exception=e)
                        self.close_current_tab()
                        continue

                # Try to go to next page
                if not self.goto_next_page():
                    self.logger.log(message="No more pages available", category='INFO')
                    break
                else:
                    self.pages_parsed += 1
                    self.logger.log(message=f"Moved to page: {self.pages_parsed + 1}", category='INFO')
                    time.sleep(2)

            except Exception as e:
                self.logger.log(message=f"Error in parse_table: {str(e)}", category='ERROR', exception=e)
                break

    def get_tender_data(self, state=None, tender_title=None):
        """Extract tender data from detail page"""
        try:
            # Set published date
            self.td.data['original_published_date'] = datetime.now().strftime('%Y/%m/%d %H:%M:%S')
            try:
                published_date = self.driver.find_element(By.XPATH, "//td[normalize-space()='ePublished Date']/following-sibling::td[2]").text
                self.td.data['original_published_date'] = fn.format_date(date_str=published_date, fmt_from=EXISTING_DATE_FORMAT)
            except:
                self.logger.log(message=f"original_published_date not found", category='WARNING')
                self.td.data['original_published_date'] = None

            # Check if date is in range
            if self.td.data['original_published_date']:
                pub_date = datetime.strptime(self.td.data['original_published_date'], '%Y/%m/%d %H:%M:%S').date()
                threshold = date.today() - timedelta(START_DAYS_AGO)
                if pub_date < threshold:
                    return False

            # Tender number
            try:
                self.td.data['tender_no'] = self.driver.find_element(By.XPATH, "//td[normalize-space()='Tender Reference Number']/following-sibling::td[2]").text
            except:
                self.logger.log(message=f"tender_no not found", category='WARNING')
                self.td.data['tender_no'] = None

            # Address
            try:
                address = self.driver.find_element(By.XPATH, "//td[normalize-space()='Address']/ancestor::tr/td[3]/div").text.strip()
                location = self.driver.find_element(By.XPATH, "//td[normalize-space()='Location']/following-sibling::td[2]").text.strip()
                if state:
                    self.td.data['address'] = f"{address}, {location}, {state}, India"
                else:
                    self.td.data['address'] = f"{address}, {location}, India"
            except:
                self.logger.log(message=f"address not found", category='WARNING')
                self.td.data['address'] = "India"

            # Authority name
            try:
                self.td.data['authority_name'] = self.driver.find_element(By.XPATH, "//td[normalize-space()='Organisation Name']/ancestor::tr/td[3]/div").text
            except:
                self.logger.log(message=f"authority_name not found", category='WARNING')
                self.td.data['authority_name'] = None

            # Contact person
            try:
                self.td.data['contact_person'] = self.driver.find_element(By.XPATH, "//td[normalize-space()='Name']/ancestor::tr/td[3]/div").text
            except:
                self.logger.log(message=f"contact_person not found", category='WARNING')
                self.td.data['contact_person'] = None

            # Description
            try:
                self.td.data['description'] = self.driver.find_element(By.XPATH, "//td[normalize-space()='Work Description']/following-sibling::td[2]/div").text
            except:
                self.logger.log(message=f"description not found", category='WARNING')
                self.td.data['description'] = None

            # Tender title
            self.td.data['tender_title'] = tender_title

            # EMD
            try:
                emd = self.driver.find_element(By.XPATH, "//td[contains(normalize-space(),'EMD')]/following-sibling::td[2]").text
                self.td.data['emd'] = int(emd.replace('₹', '').replace(',', '').strip())
            except:
                self.logger.log(message=f"emd not found", category='WARNING')
                self.td.data['emd'] = "Refer Documents"

            # Documents
            try:
                self.td.data['documents'] = self.driver.find_element(By.XPATH, "//td[normalize-space()='Tender Document']/following-sibling::td[2]//a").get_attribute("href")
            except:
                self.logger.log(message=f"documents not found", category='WARNING')
                self.td.data['documents'] = None

            # Closing date
            try:
                closing_date = self.driver.find_element(By.XPATH, "//td[normalize-space()='Bid Submission End Date']/following-sibling::td[2]").text
                self.td.data['closing_date'] = fn.format_date(date_str=closing_date, fmt_from=EXISTING_DATE_FORMAT)
            except:
                self.logger.log(message=f"closing_date not found", category='WARNING')
                self.td.data['closing_date'] = None

            # UID
            try:
                self.td.data['uid'] = self.driver.find_element(By.XPATH, "//td[normalize-space()='Tender Reference Number']/following-sibling::td[2]").text
            except:
                self.logger.log(message=f"uid not found", category='WARNING')
                self.td.data['uid'] = None

            self.logger.log(message=f"Data fetched - Date: {self.td.data['original_published_date']}, Tender No.: {self.td.data['tender_no']}", category='INFO')
            return True

        except Exception as e:
            self.logger.log(message=f"Error in get_tender_data: {str(e)}", category='ERROR', exception=e)
            return False

    def goto_next_page(self):
        """Navigate to next page if available"""
        try:
            next_page = self.driver.find_element(By.XPATH, "//div[@align='right']//a[@class='paginate_button'][normalize-space()='Next »']")
            if next_page and next_page.is_enabled():
                next_page.click()
                time.sleep(2)
                return True
            return False
        except:
            return False

    def close_current_tab(self):
        """Close current tab and switch back to main window"""
        try:
            if len(self.driver.window_handles) > 1:
                self.driver.close()
                self.driver.switch_to.window(self.driver.window_handles[0])
        except Exception as e:
            self.logger.log(message=f"Error closing tab: {str(e)}", category='WARNING')

    def set_static_values(self):
        """Set static field values"""
        self.td.data['tender_type'] = 'Live'
        self.td.data['country'] = 'India'
        self.td.data['regions'] = 'South Asia, Asia'
        self.td.data['tender_competition'] = 'Not-Specified'
        self.td.data['telephone'] = "Refer Documents"
        self.td.data['fax_number'] = "Refer Documents"
        self.td.data['email'] = "Refer Documents"
        self.td.data['estimated_cost'] = "Refer Documents"

    def clean_data(self):
        """Clean and format data"""
        try:
            self.td.cleanup()
            self.logger.log(message=f'Successfully cleaned and formatted document fields.', category='DEBUG')
        except Exception as e:
            self.logger.log(message=f'Error cleaning up the document fields.', category='ERROR', exception=e)

    def date_after_n_days(self, _n_days: int, date_str: str):
        """Get date after n days"""
        today = datetime.now()
        previous_date = today - timedelta(days=_n_days)
        formatted_date = previous_date.strftime(date_str)
        return formatted_date


if __name__ == '__main__':
    try:
        Scraper()
    except Exception as e:
        logger.log(message="Error while running script.", category='ERROR', exception=e)