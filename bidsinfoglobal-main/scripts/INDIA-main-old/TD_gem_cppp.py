import time
import warnings
import logging

from deep_translator import GoogleTranslator
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from datetime import date, datetime, timedelta
from dateutil.relativedelta import relativedelta
from bidsinfoglobal import bigclass, functions as fn, output_json, logs, config


URL = "https://eprocure.gov.in/cppp/gemtender"
WEB_URL_NAME = "Gem_Cppp"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = "%d-%b-%Y %I:%M %p"
START_DAYS_AGO = 1
END_DAYS_AGO = 0
START_PAGE = 1


scrape_complete = False
scrape_retries = 1
date_matched_retry = 100000 # if not any threshold match after 'date_matched_retry' script auto end
golbal_break = False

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
        global scrape_retries, golbal_break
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
                if golbal_break == True:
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

            # Navigate to last page first to start with latest data
            self.navigate_to_last_page()
            self.parse_table()
            
        except Exception as e:
            self.logger.log(message=f"Exception while running script.",
                            category='ERROR', exception=e)
            scrape_retries -= 1

        self.driver.quit()

        if not scrape_complete and scrape_retries >= 0:
            self.main(self.pages_parsed + 1)

    
    def navigate_to_last_page(self):
        """Navigate to the last page to start with latest data"""
        try:
            last_page = WebDriverWait(self.driver, 10).until(
                EC.presence_of_element_located((By.XPATH, "//div[@align='right']//a[@class='paginate_button'][normalize-space()='Next »']/preceding-sibling::a[1]"))
            )
            page_count = int(last_page.text)
            self.driver.execute_script("arguments[0].click();", last_page)
            time.sleep(2)
            self.logger.log(message=f"Navigated to last page: {page_count}",
                            category='INFO')
        except Exception as e:
            self.logger.log(message="Could not navigate to last page. Starting from current page.",
                            category='WARNING', exception=e)

   
    def parse_table(self):
        global scrape_retries, scrape_complete, golbal_break
        MAX_RETRIES = 2
        row_index = 0
        retries = MAX_RETRIES
        time.sleep(3)
        
        try:
            table_rows = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_all_elements_located((By.XPATH, "//table[@id='table']/tbody//tr"))
            )
        except Exception as e:
            self.logger.log(message="Could not find table rows.",
                            category='ERROR', exception=e)
            return

        # Parsing through all rows in the current page
        while row_index < len(table_rows):
            if golbal_break == True:
                self.logger.log(message='Fetched Data within the Published Date',
                            category='INFO')
                return
            try:
                # Initializing tender object
                self.td = bigclass.Tenders(WEB_URL_NAME)
                self.td.data['published_date'] = fn.get_dwt()
                self.set_static_values()

                date_in_range = False
                time.sleep(0.5)  # reduce scraping rate

                # Get organisation name from current row
                organisation_name = self.get_organisation_name(table_rows[row_index])
                
                # Open tender details page
                if self.tender_details_page(row=table_rows[row_index]):
                    date_in_range = self.parse_date_and_data(organisation_name)
                    
                    if date_in_range:
                        self.clear_extra_tabs()
                        # Cleaning and Storing Data
                        self.clean_data()
                        self.json_saver.update(self.td.data)
                        self.logger.log(message=f'Document data added to database.',
                                        category='INFO')

                        self.total_scraped += 1
                        self.logger.log(
                            message=f"Documents scraped in this session: {self.total_scraped}. Current Page: {self.pages_parsed + 1}",
                            category='INFO')
                    else:
                        self.clear_extra_tabs()
                else:
                    self.clear_extra_tabs()
                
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
        
        # Moving to the previous page after page has been parsed (going backwards for latest data)
        self.pages_parsed += 1
        self.logger.log(message=f"Pages parsed: {self.pages_parsed}",
                        category='INFO')
        if self.goto_previous_page():
            self.parse_table()
            scrape_retries = 1
        else:
            scrape_complete = True

    def goto_previous_page(self):
        """Go to previous page (since we're going backwards from latest data)"""
        try:
            previous_page_button = WebDriverWait(self.driver, timeout=5).until(
                EC.presence_of_element_located((By.XPATH, "//div[@align='right']//a[@class='paginate_button'][normalize-space()='« Previous']"))
            )
            self.driver.execute_script("arguments[0].click();", previous_page_button)
            time.sleep(2)
            return True
        except:
            return False

    def get_organisation_name(self, row):
        """Extract organisation name from table row"""
        try:
            organisation_name = row.find_element(By.XPATH, "./td[6]").text.strip()
            if "N/A" in organisation_name:
                organisation_name = row.find_element(By.XPATH, "./td[7]").text.strip()
            return organisation_name
        except Exception as e:
            self.logger.log(message='Error getting organisation name.',
                            category='WARNING', exception=e)
            return None
        
    def parse_date_and_data(self, organisation_name):
        """Parse date and other data from details page"""
        global date_matched_retry, golbal_break
        
        try:
            # Parse published date
            published_date = self.driver.find_element(By.XPATH, "//td[normalize-space()='Bid Start Date']/following-sibling::td[2]").text.strip()
            published_date_formatted = fn.format_date(published_date, EXISTING_DATE_FORMAT)
            
            in_range = fn.is_date_within_threshold(published_date_formatted, START_DAYS_AGO, END_DAYS_AGO)
            
            if in_range == -1 and date_matched_retry > 100:
                date_matched_retry = 100
                date_matched_retry -= 1
                if date_matched_retry <= 0:
                    golbal_break = True
                self.logger.log(message=f"Published Date '{published_date_formatted}' is not within the given threshold, out of date matched count is: {date_matched_retry}")
                return False
            elif in_range != 0:
                self.logger.log(message=f"Published Date '{published_date_formatted}' is not within the given threshold")
                date_matched_retry -= 1
                if date_matched_retry <= 0:
                    golbal_break = True
                return False

            self.td.data['original_published_date'] = published_date_formatted
            self.logger.log(message='Successfully scraped published_date field.',
                            category='DEBUG')
            
            # Parse other fields
            self.parse_tender_details(organisation_name)
            return True
            
        except Exception as e:
            self.logger.log(message='Could not scrape original_published_date field.',
                            category='WARNING', exception=e)
            return False

    def parse_tender_details(self, organisation_name):
        """Parse all tender details from the details page"""
        
        # Set authority name
        self.td.data['authority_name'] = organisation_name if organisation_name else "Refer Documents"
        
        try:
            self.td.data['tender_no'] = self.driver.find_element(By.XPATH, "//td[normalize-space()='Bid Id']/ancestor::tr/td[3]/div").text.strip()
            self.logger.log(message='Successfully scraped tender_no field.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message='Error scraping tender_no field.',
                            category='ERROR', exception=e)

        try:
            self.td.data['contact_person'] = self.driver.find_element(By.XPATH, "//td[normalize-space()='Buyer Name']/ancestor::tr/td[3]/div").text.strip()
            self.logger.log(message='Successfully scraped contact_person field.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message='Error scraping contact_person field.',
                            category='ERROR', exception=e)

        try:
            self.td.data['tender_title'] = self.driver.find_element(By.XPATH, "//td[normalize-space()='Product Category']/ancestor::tr/td[3]/div").text.strip()
            self.logger.log(message='Successfully scraped tender_title field.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message='Error scraping tender_title field.',
                            category='ERROR', exception=e)

        try:
            self.td.data['description'] = self.driver.find_element(By.XPATH, "//td[normalize-space()='Product Category']/ancestor::tr/td[3]/div").text.strip()
            self.logger.log(message='Successfully scraped description field.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message='Error scraping description field.',
                            category='ERROR', exception=e)

        try:
            closing_date = self.driver.find_element(By.XPATH, "//td[normalize-space()='Bid End Date']/following-sibling::td[2]").text.strip()
            self.td.data['closing_date'] = fn.format_date(closing_date, EXISTING_DATE_FORMAT)
            self.logger.log(message='Successfully scraped closing_date field.',
                            category='DEBUG')
        except Exception as e:
            self.td.data['closing_date'] = fn.date_after_n_months(6, fn.get_dwt()) # Use only if mentioned in the document
            self.logger.log(message='Error scraping closing_date field.',
                            category='ERROR', exception=e)

        try:
            self.td.data['documents'] = self.driver.find_element(By.XPATH, "//td[normalize-space()='Bid Document']/following-sibling::td[2]//a").get_attribute("href")
            self.logger.log(message='Successfully scraped documents field.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message='Error scraping documents field.',
                            category='ERROR', exception=e)

        # Set UID
        try:
            self.td.data['uid'] = self.td.data['tender_no'] if self.td.data['tender_no'] else "Refer Documents"
        except Exception as e:
            self.logger.log(message='Error setting uid field.',
                            category='ERROR', exception=e)
            
    def tender_details_page(self, row=None, retries=2):
        """Open tender details page in new tab"""
        try:
            tender_details_link = WebDriverWait(row, timeout=5).until(
                EC.presence_of_element_located((By.XPATH, "./td[4]/a"))
            )
            
            # Open in new tab using ActionChains
            ActionChains(self.driver).key_down(Keys.CONTROL).click(tender_details_link).key_up(Keys.CONTROL).perform()
            time.sleep(2)
            
            # Switch to new tab
            self.goto_tab(1)
            self.driver.implicitly_wait(5)
            
            return True
        except Exception as e:
            if retries == 0:
                self.logger.log(
                    message=f"Ran out of retries. Tender details page isn't loading. TERMINATING SCRIPT.",
                    category='CRITICAL', exception=e)
                self.clear_extra_tabs()
                return False
            else:
                self.logger.log(
                    message=f"Error occurred while opening tender details page. Try again to load page. retries left: {retries}",
                    category='ERROR', exception=e)
                retries -= 1
                time.sleep(2)
                self.clear_extra_tabs()
                return self.tender_details_page(row=row, retries=retries)
                
    def set_static_values(self):
        """Set static field values"""
        self.td.data['tender_type'] = "Live"
        self.td.data['tender_competition'] = "Not-Specified"
        self.td.data['country'] = "India"
        self.td.data['regions'] = "South Asia, SAARC, Asia, Asia Pacific"
        self.td.data['funding_agency'] = "Self-Funded"
        self.td.data['emd'] = "Refer Documents"
        self.td.data['estimated_cost'] = "Refer Documents"
        self.td.data['telephone'] = "Refer Documents"
        self.td.data['fax_number'] = "Refer Documents"
        self.td.data['email'] = "Refer Documents"
        self.td.data['address'] = "Country India"

    def clean_data(self):
        """Clean data and additional formatting"""
        try:
            self.td.cleanup(filler='', translate_fields=[]) # Add translation fields if needed: 'tender_title','description'
            self.logger.log(message=f'Successfully cleaned and formatted document fields.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message=f'Error cleaning up the document fields.',
                            category='ERROR', exception=e)
            
    def goto_tab(self, n):
        """Switch to specific tab"""
        self.driver.switch_to.window(self.driver.window_handles[n])

    def clear_extra_tabs(self):
        """Close extra tabs and return to main tab"""
        for tab in self.driver.window_handles[1:]:
            self.driver.switch_to.window(tab)
            self.driver.close()
        self.driver.switch_to.window(self.driver.window_handles[0])

    def date_after_n_days(self, _n_days: int, date_str: str):
        """Calculate date after n days from today"""
        today = datetime.now()
        previous_date = today - timedelta(days=_n_days)
        formatted_date = previous_date.strftime(date_str) # Format the date as given date_str
        return formatted_date


if __name__ == '__main__':
    try:
        Scraper()
    except Exception as e:
        logger.log(message="Error while running script.",
                   category='ERROR', exception=e)