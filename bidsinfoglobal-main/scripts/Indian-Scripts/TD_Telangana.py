import time
import warnings
import logging
import random
from datetime import datetime, timedelta

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from selenium.common.exceptions import ElementClickInterceptedException, TimeoutException

from bidsinfoglobal import bigclass, functions as fn, output_json, logs, config

URL = "https://tender.telangana.gov.in/login.html"
WEB_URL_NAME = "Telangana_IN"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = "%d/%m/%Y %I:%M %p"
START_DAYS_AGO = 500
END_DAYS_AGO = 0

scrape_complete = False
scrape_retries = 1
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

    def main(self, start_page=1):
        global scrape_retries, global_break
        try:
            # Setting up the chromedriver
            try:
                self.driver = fn.init_chrome_driver(options_list=['--headless', '--ignore-certificate-errors','--ignore-ssl-errors'])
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

            # Navigate to the correct tab
            self.navigate_to_tab()
            self.parse_table()

        except Exception as e:
            self.logger.log(message=f"Exception while running script.",
                            category='ERROR', exception=e)
            scrape_retries -= 1

        self.driver.quit()

        if not scrape_complete and scrape_retries >= 0:
            self.main(self.pages_parsed + 1)

    def navigate_to_tab(self):
        try:
            tab_element = WebDriverWait(self.driver, 20).until(
                EC.element_to_be_clickable((By.ID, "tab1default"))
            )
            click_successful = self.safe_click_element(tab_element)
            if click_successful:
                self.logger.log(message=f"Clicked tab with ID: tab1default", category='INFO')
                time.sleep(random.uniform(2, 7))
                
                # Click on the "More..." button
                more_button = WebDriverWait(self.driver, 20).until(
                    EC.element_to_be_clickable((By.ID, "viewCurrentall"))
                )
                click_successful = self.safe_click_element(more_button)
                if click_successful:
                    self.logger.log(message=f"Clicked 'More...' button with ID: viewCurrentall", category='INFO')
                    time.sleep(random.uniform(2, 7))
                else:
                    self.logger.log(message="Failed to click 'More...' button", category='WARNING')
            else:
                self.logger.log(message="Failed to click tab element", category='WARNING')
        except Exception as e:
            self.logger.log(message=f"Error navigating to tab or clicking More button: {str(e)}",
                            category='ERROR')

    def parse_table(self):
        global scrape_retries, scrape_complete, global_break
        MAX_RETRIES = 2
        row_index = 0
        retries = MAX_RETRIES
        time.sleep(3)
        
        try:
            table_rows = WebDriverWait(self.driver, timeout=30).until(
                EC.presence_of_all_elements_located((By.XPATH, "//table[@id='pagetable13']/tbody/tr"))
            )
            self.logger.log(message=f"Table with ID 'pagetable13' loaded.", category='INFO')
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
                time.sleep(random.uniform(2, 7))  # Random delay to avoid bot detection

                date_in_range = self.parse_date(row=table_rows[row_index])               
                if date_in_range:
                    self.get_tender_details(row=table_rows[row_index])
                    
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
        global global_break
        try:
            date_element = row.find_element(By.XPATH, ".//td[7]")  # Published Date & Time
            published_date_str = date_element.text.strip()
            published_date = datetime.strptime(published_date_str, EXISTING_DATE_FORMAT)
            self.td.data['original_published_date'] = fn.format_date(date_str=published_date_str, fmt_from=EXISTING_DATE_FORMAT)
            
            # Check date threshold
            in_range = fn.is_date_within_threshold(self.td.data['original_published_date'], START_DAYS_AGO, END_DAYS_AGO)
            if in_range == -1:
                global_break = True
                self.logger.log(message=f"Published Date '{self.td.data['original_published_date']}' is older than threshold. Stopping scraping.",
                               category='INFO')
                return False
            elif in_range != 0:
                self.logger.log(message=f"Published Date '{self.td.data['original_published_date']}' is not within the given threshold",
                               category='INFO')
                return False
                
            self.logger.log(message='Successfully scraped original_published_date field.',
                            category='DEBUG')
            return True
            
        except Exception as e:
            self.logger.log(message='Could not scrape original_published_date field.',
                            category='WARNING', exception=e)
            return False

    def get_tender_details(self, row=None):
        try:
            columns = row.find_elements(By.TAG_NAME, 'td')
            if len(columns) > 0:
                self.td.data['authority_name'] = columns[3].text.strip()
                self.logger.log(message='Successfully scraped authority_name field.',
                                category='DEBUG')
                
                self.td.data['address'] = columns[9].text.strip() if len(columns) > 9 else 'Refer to Contact Details'
                self.logger.log(message='Successfully scraped address field.',
                                category='DEBUG')
                
                self.td.data['telephone'] = columns[8].text.strip() if len(columns) > 8 else 'Refer Documents'
                self.logger.log(message='Successfully scraped telephone field.',
                                category='DEBUG')
                
                self.td.data['email'] = columns[7].text.strip() if len(columns) > 7 else 'Refer Documents'
                self.logger.log(message='Successfully scraped email field.',
                                category='DEBUG')
                
                self.td.data['contact_person'] = 'Officer Inviting Bids'
                self.logger.log(message='Successfully set contact_person field.',
                                category='DEBUG')
                
                self.td.data['tender_no'] = columns[1].text.strip()
                self.logger.log(message='Successfully scraped tender_no field.',
                                category='DEBUG')
                
                self.td.data['tender_title'] = columns[4].text.strip()
                self.logger.log(message='Successfully scraped tender_title field.',
                                category='DEBUG')
                
                self.td.data['description'] = columns[4].text.strip()
                self.logger.log(message='Successfully scraped description field.',
                                category='DEBUG')
                
                self.td.data['closing_date'] = columns[8].text.strip()
                self.logger.log(message='Successfully scraped closing_date field.',
                                category='DEBUG')
                
                self.td.data['estimated_cost'] = columns[5].text.strip()

                if self.td.data['estimated_cost'] in ('', 'NA', '0.00'):
                    self.td.data['estimated_cost'] = 'Refer Documents'
                elif not self.td.data['estimated_cost'].lower().startswith('inr'):
                    self.td.data['estimated_cost'] = f"INR {self.td.data['estimated_cost']}"

                self.logger.log(
                    message='Successfully scraped estimated_cost field.',
                    category='DEBUG'
)
                
                self.td.data['documents'] = 'https://tender.telangana.gov.in/TenderDetailsHome.html#'
                self.logger.log(message='Successfully set documents field.',
                                category='DEBUG')
                
                self.td.data['uid'] = columns[1].text.strip()
                self.logger.log(message='Successfully set uid field.',
                                category='DEBUG')
                
                self.td.data['big_ref_no'] = columns[0].text.strip()
                self.logger.log(message='Successfully scraped big_ref_no field.',
                                category='DEBUG')
                
        except Exception as e:
            self.logger.log(message=f'Error scraping tender details: {str(e)}',
                            category='ERROR')

    def goto_next_page(self):
        try:
            next_page_button = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.LINK_TEXT, "Next"))
            )
            click_successful = self.safe_click_element(next_page_button)
            if click_successful:
                time.sleep(random.uniform(2, 7))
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
        self.td.data['tender_type'] = "Live"
        self.td.data['state'] = "Telangana"
        self.td.data['tender_competition'] = "Tender Type"
        self.td.data['country'] = "India"
        self.td.data['regions'] = "South Asia, SAARC, Asia, Asia Pacific"
        self.td.data['funding_agency'] = "Self-Funded"
        self.td.data['emd'] = "Refer Documents"
        self.td.data['fax_number'] = "Refer Documents"
        self.td.data['sectors'] = "N/A"
        self.td.data['cpv_codes'] = "N/A"
        self.td.data['script_name'] = "telangana_tender"

    def clean_data(self):
        try:
            if self.td.data['documents'] is None or not isinstance(self.td.data['documents'], str):
                self.logger.log(message=f"Invalid documents field: {self.td.data['documents']}. Converting to empty string.",
                                category='WARNING')
                self.td.data['documents'] = ""
            
            self.td.cleanup(filler='', translate_fields=[])
            self.logger.log(message=f'Successfully cleaned and formatted document fields.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message=f'Error cleaning up the document fields.',
                            category='ERROR', exception=e)

    def date_after_n_days(self, _n_days: int, date_str: str):
        today = datetime.now()
        previous_date = today - timedelta(days=_n_days)
        formatted_date = previous_date.strftime(date_str)
        return formatted_date

if __name__ == '__main__':
    try:
        Scraper()
    except Exception as e:
        logger.log(message="Error while running script.",
                   category='ERROR', exception=e)