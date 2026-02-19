import time
import warnings
import logging
import random
import html
import json
import csv
import os
import pandas as pd
import re
from datetime import date, datetime, timedelta
from dateutil.relativedelta import relativedelta

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.keys import Keys
from selenium.common.exceptions import ElementClickInterceptedException, TimeoutException

from bidsinfoglobal import bigclass, functions as fn, output_json, logs, config

URL = "https://bidnext.gem.gov.in/bidnext/public.jsp"
WEB_URL_NAME = "BidnextRail_IN"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = "%d-%m-%Y %H:%M:%S"
DELTA_COUNT = 1  # time delta count

scrape_complete = False
scrape_retries = 1
global_break = False

logger = logs.Logging(SCRIPT_NAME)

class Scraper:
    def __init__(self):
        self.total_scraped = 0
        self.pages_parsed = 0
        self.logger = logger
        self.threshold = date.today() - timedelta(DELTA_COUNT)
        self.threshold_matched = False
        self.page_count = 1

        # Ignoring all warnings from modules
        warnings.filterwarnings("ignore", category=FutureWarning)

        # Suppress all logs below ERROR level
        logging.basicConfig(level=logging.ERROR)

        self.logger.log(f"Starting data fetching with threshold date: {self.threshold}",
                        category='INFO')
        self.json_saver = output_json.DataSaver(SCRIPT_NAME, fields=config.TD_FIELDS)

        self.main()

        # Save any unsaved data to json
        self.json_saver.save_to_json()
        self.logger.log(f"All data stored as JSON. SCRAPED {self.total_scraped} documents.",
                        category='INFO')

    def main(self):
        global scrape_retries, global_break
        try:
            # Setting up the chromedriver
            try:
                self.driver = fn.init_chrome_driver(options_list=['--headless', '--disable-gpu',
            '--no-sandbox','--disable-dev-shm-usage'])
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

            # Setup search filters and parse data
            self.setup_search_filters()
            self.parse_tenders()

        except Exception as e:
            self.logger.log(message=f"Exception while running script.",
                            category='ERROR', exception=e)
            scrape_retries -= 1

        self.driver.quit()

        if not scrape_complete and scrape_retries >= 0:
            self.main()

    def setup_search_filters(self):
        """Setup search filters: Date Type: Tender Publishing Date, Sorting: Desc"""
        try:
            time.sleep(9)
            
            # Set date type to Tender Publishing Date
            date_type = WebDriverWait(self.driver, 10).until(
                EC.element_to_be_clickable((By.XPATH, "//select[@id='BID_SEARCH_FRM-DATE_SELECT']"))
            )
            date_type.click()
            
            tp_date = WebDriverWait(self.driver, 10).until(
                EC.element_to_be_clickable((By.XPATH, "//option[@value='TENDER_PUBLISHING_DATE']"))
            )
            tp_date.click()
            
            # Set sorting to Descending
            sorting = WebDriverWait(self.driver, 10).until(
                EC.element_to_be_clickable((By.XPATH, "//select[@id='BID_SEARCH_FRM-SORTING_SELECT']"))
            )
            sorting.click()
            
            desc = WebDriverWait(self.driver, 10).until(
                EC.element_to_be_clickable((By.XPATH, "//option[@value='DESC']"))
            )
            desc.click()
            
            time.sleep(5)
            
            # Click search button
            search = WebDriverWait(self.driver, 10).until(
                EC.element_to_be_clickable((By.XPATH, "//i[@name='search']"))
            )
            search.click()
            
            self.logger.log(message="Search filters setup successfully", category='INFO')
            
        except Exception as e:
            self.logger.log(message=f"Error setting up search filters: {str(e)}", 
                           category='ERROR', exception=e)
            raise

    def parse_tenders(self):
        """Parse all tender data from multiple pages"""
        global scrape_retries, scrape_complete, global_break
        
        self.driver.implicitly_wait(10)
        
        while not self.threshold_matched and not global_break:
            try:
                time.sleep(1)
                all_links = WebDriverWait(self.driver, 10).until(
                    EC.presence_of_all_elements_located((By.XPATH, "//div[@class='ws-list-row renderedRecords']"))
                )
                
                self.logger.log(message=f"Found {len(all_links)} tenders on page {self.page_count}",
                            category='INFO')
                
                # Process each tender on current page
                for link in all_links:
                    if self.threshold_matched or global_break:
                        break

                    # ✅ Added block starts here
                    try:
                        # Initializing tender object
                        self.td = bigclass.Tenders(WEB_URL_NAME)
                        self.td.data['published_date'] = fn.get_dwt()
                        self.set_static_values()

                        date_in_range = False
                        time.sleep(0.5) # reduce scraping rate
                    except Exception as e:
                        self.logger.log(message=f"Error initializing tender data: {str(e)}", category='ERROR', exception=e)
                        continue  # Skip this tender and move on
                    # ✅ Added block ends here

                    date_in_range = self.get_tender_data(link_element=link)
                    
                    if not date_in_range:
                        self.logger.log(message="Date threshold reached. Stopping scraping.",
                                    category='INFO')
                        self.threshold_matched = True
                        global_break = True
                        break
                    else:
                        # Store the data
                        self.json_saver.update(self.td.data)
                        self.total_scraped += 1
                        self.logger.log(message=f"Tender data stored. Total scraped: {self.total_scraped}",
                                    category='INFO')
                
                # Navigate to next page if threshold not reached
                if not self.threshold_matched and not global_break:
                    if not self.goto_next_page():
                        self.logger.log(message="No more pages available. Scraping complete.",
                                    category='INFO')
                        break
                        
            except Exception as e:
                self.logger.log(message=f"Error parsing tenders on page {self.page_count}: {str(e)}",
                            category='ERROR', exception=e)
                break


    def get_tender_data(self, link_element):
        """Fetch related tender data from a single tender element"""
        try:
            # Initialize tender object
            self.td = bigclass.Tenders(WEB_URL_NAME)
            self.td.data['published_date'] = datetime.now().strftime('%Y/%m/%d %H:%M:%S')
            self.set_static_values()
            
            # Extract tender number
            try:
                self.td.data['tender_no'] = link_element.find_element(
                    By.XPATH, ".//strong[contains(normalize-space(),'Railway Tender Number:')]/parent::p/a"
                ).text.strip()
                self.logger.log(message='Successfully scraped tender_no field.', category='DEBUG')
            except Exception as e:
                self.logger.log(message=f"tender_no not found: {str(e)}", category='WARNING')
                self.td.data['tender_no'] = None
            
            # Extract and validate published date
            try:
                published_date_str = link_element.find_element(
                    By.XPATH, ".//strong[contains(normalize-space(),'Published Date:')]/parent::p/span"
                ).text.strip()
                self.td.data['original_published_date'] = fn.format_date(
                    date_str=published_date_str, fmt_from=EXISTING_DATE_FORMAT
                )
                
                # Check date threshold
                if (self.td.data['original_published_date'] is not None and 
                    datetime.strptime(self.td.data['original_published_date'], '%Y/%m/%d %H:%M:%S').date() < self.threshold):
                    self.logger.log(message=f"Time delta match for date: {self.td.data['original_published_date']}", 
                                   category='INFO')
                    return False
                    
                self.logger.log(message='Successfully scraped original_published_date field.', category='DEBUG')
            except Exception as e:
                self.logger.log(message=f"original_published_date not found: {str(e)}", category='WARNING')
                self.td.data['original_published_date'] = None
            
            # Extract authority name
            try:
                self.td.data['authority_name'] = link_element.find_element(
                    By.XPATH, ".//strong[contains(normalize-space(),'Zone Name:')]/parent::p"
                ).text.replace("Zone Name: ","").strip()
                self.logger.log(message='Successfully scraped authority_name field.', category='DEBUG')
            except Exception as e:
                self.logger.log(message=f"authority_name not found: {str(e)}", category='WARNING')
                self.td.data['authority_name'] = None
            
            # Extract tender title
            try:
                title_button = link_element.find_element(
                    By.XPATH, ".//strong[contains(normalize-space(),'Tender Title:')]/parent::p/span/button"
                )
                title_button.click()
                title = self.handle_popup()
                if title == '':
                    title = link_element.find_element(
                        By.XPATH, ".//strong[contains(normalize-space(),'Tender Title:')]/parent::p/span"
                    ).text.strip()
                self.td.data['tender_title'] = title
                self.logger.log(message='Successfully scraped tender_title field.', category='DEBUG')
            except Exception as e:
                self.logger.log(message=f"tender_title not found: {str(e)}", category='WARNING')
                self.td.data['tender_title'] = None
            
            # Extract closing date
            try:
                closing_date_str = link_element.find_element(
                    By.XPATH, ".//strong[contains(normalize-space(),'Close Date:')]/parent::p/span"
                ).text.strip()
                self.td.data['closing_date'] = fn.format_date(
                    date_str=closing_date_str, fmt_from=EXISTING_DATE_FORMAT
                )
                self.logger.log(message='Successfully scraped closing_date field.', category='DEBUG')
            except Exception as e:
                self.logger.log(message=f"closing_date not found: {str(e)}", category='WARNING')
                six_months_later = datetime.today() + relativedelta(months=6)
                formatted_six_months_later = six_months_later.strftime("%d-%m-%Y %H:%M:%S")
                self.td.data['closing_date'] = fn.format_date(
                    date_str=formatted_six_months_later, fmt_from=EXISTING_DATE_FORMAT
                )
            
            # Extract documents link
            try:
                self.td.data['documents'] = link_element.find_element(
                    By.XPATH, ".//strong[contains(normalize-space(),'Railway Tender Number:')]/parent::p/a"
                ).get_attribute('href')
                self.logger.log(message='Successfully scraped documents field.', category='DEBUG')
            except Exception as e:
                self.logger.log(message=f"documents not found: {str(e)}", category='WARNING')
                self.td.data['documents'] = None
            
            # Set additional fields
            self.td.data['description'] = self.td.data['tender_title']
            self.td.data['uid'] = self.td.data['tender_no']
            
            # Clean and format data
            self.clean_data()
            
            self.logger.log(message=f"Data fetched for Tender No.: {self.td.data['tender_no']}", 
                           category='INFO')
            return True
            
        except Exception as e:
            self.logger.log(message=f"Error fetching tender data: {str(e)}", 
                           category='ERROR', exception=e)
            return True  # Continue processing other tenders

    def handle_popup(self):
        """Handle popup dialog that appears when clicking tender title"""
        try:
            time.sleep(1)
            self.logger.log(message="Popup dialog detected", category="DEBUG")
            
            tender_title = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.XPATH, "//div[@class='panel-body ct-model__panel-body ct-app__content']"))
            ).text.strip()
            
            # Close the modal using OK button
            ok_button = self.driver.find_element(By.CLASS_NAME, "dialogBtnYes")
            ok_button.click()
            self.logger.log(message="Popup dialog closed", category="DEBUG")
            return tender_title
            
        except Exception as e:
            self.logger.log(message=f"No popup dialog present or error handling popup: {str(e)}", 
                           category="DEBUG")
            return ''

    def goto_next_page(self):
        """Navigate to next page if available"""
        try:
            # Check if we're on the last page
            try:
                last_page = WebDriverWait(self.driver, 1).until(
                    EC.presence_of_element_located((By.XPATH, "(//li[contains(@class,'disabled')])[1]/a[contains(@aria-label,'Next')]"))
                )
                self.logger.log(message=f"Last page {self.page_count} reached. Data fetching complete.", 
                               category='INFO')
                return False
                
            except TimeoutException:
                # Try to click next page
                next_page = WebDriverWait(self.driver, 1).until(
                    EC.element_to_be_clickable((By.XPATH, "//a[contains(@aria-label,'Next')]"))
                )
                
                click_successful = self.safe_click_element(next_page)
                if click_successful:
                    # Wait for page to load
                    for i in range(10):
                        try:
                            WebDriverWait(self.driver, 1).until(
                                EC.presence_of_element_located((By.XPATH, "//div[@class='container-fluid shimmer']"))
                            )
                            time.sleep(2)
                        except TimeoutException:
                            break
                    
                    self.logger.log(message=f"Page {self.page_count} data fetching complete. Moving to next page.", 
                                   category='INFO')
                    self.page_count += 1
                    time.sleep(1)
                    return True
                else:
                    self.logger.log(message="Failed to click next page button", category='WARNING')
                    return False
                    
        except Exception as e:
            self.logger.log(message=f"Error navigating to next page: {str(e)}", 
                           category='ERROR', exception=e)
            return False

    def safe_click_element(self, element, max_attempts=3):
        """Safely click an element with multiple fallback methods"""
        for attempt in range(max_attempts):
            try:
                element.click()
                return True
            except ElementClickInterceptedException:
                try:
                    self.driver.execute_script("arguments[0].click();", element)
                    return True
                except:
                    try:
                        ActionChains(self.driver).move_to_element(element).click().perform()
                        return True
                    except:
                        try:
                            self.driver.execute_script("arguments[0].scrollIntoView(true);", element)
                            time.sleep(0.5)
                            element.click()
                            return True
                        except:
                            if attempt < max_attempts - 1:
                                time.sleep(1)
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
        """Set static values for tender data"""
        self.td.data['address'] = "Country India"
        self.td.data['telephone'] = "Refer Documents"
        self.td.data['email'] = "Refer Documents"
        self.td.data['contact_person'] = "Refer Documents"
        self.td.data['tender_type'] = 'Live'
        self.td.data['tender_competition'] = 'Not-Specified'
        self.td.data['country'] = 'India'
        self.td.data['regions'] = 'South Asia, Asia'
        self.td.data['emd'] = "Refer Documents"
        self.td.data['estimated_cost'] = "Refer Documents"

    def clean_data(self):
        """Clean and format the tender data"""
        try:
            if self.td.data['documents'] is None or not isinstance(self.td.data['documents'], str):
                self.logger.log(message=f"Invalid documents field: {self.td.data['documents']}. Converting to empty string.",
                                category='WARNING')
                self.td.data['documents'] = ""
            
            self.td.cleanup()  # translate_fields=['authority_name','address','description','tender_title']
            self.logger.log(message=f'Successfully cleaned and formatted document fields.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message=f'Error cleaning up the document fields.',
                            category='ERROR', exception=e)

    def is_valid_email(self, email):
        """Validate email format using regex"""
        email_regex = r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$'
        return bool(re.match(email_regex, email))

if __name__ == '__main__':
    try:
        Scraper()
    except Exception as e:
        logger.log(message="Error while running script.",
                   category='ERROR', exception=e)