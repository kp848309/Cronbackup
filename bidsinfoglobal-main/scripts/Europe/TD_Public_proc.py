import os
import sys
import time
import warnings
import logging
import re
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from datetime import date, datetime, timedelta
from dateutil.relativedelta import relativedelta
from selenium.common.exceptions import NoSuchElementException, TimeoutException, ElementClickInterceptedException, \
    StaleElementReferenceException

sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from bidsinfoglobal import functions as fn, output_json, logs, config, bigclass

URL = "https://www.publicprocurement.be/bda?page=1&includeOrganisationChildren=true&formTypes=PLANNING&formTypes=COMPETITION"
WEB_URL_NAME = "publicprocur_be"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = "%d/%m/%Y"
START_DAYS_AGO = 1
END_DAYS_AGO = 0
START_PAGE = 1

scrape_complete = False
scraped_pages = 0
scrape_retries = 1
date_matched_retry = 100000  # if not any threshold match after 'date_matched_retry' script auto end
golbal_break = False
golbal_break_ca = False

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

        self.logger.log(
            f"Starting data fetching between dates {self.date_after_n_days(START_DAYS_AGO, '%d/%m/%Y')} to {self.date_after_n_days(END_DAYS_AGO, '%d/%m/%Y')}.",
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
                self.driver = fn.init_chrome_driver(options_list=['--headless',
                                                                  "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/87.0.4280.88 Safari/537.36"])  #'--headless','--ignore-certificate-errors','--allow-running-insecure-content','--disable-web-security','--log-level=3' ## when script final make it headless
                self.driver.maximize_window()
                self.logger.log(message=f"Initialized chromedriver.",
                                category='INFO')
            except Exception as e:
                scrape_retries -= 1
                self.logger.log(message="Chromedriver could not be initialized. TERMINATING SCRIPT.",
                                category='CRITICAL', exception=e)

            # Loading website
            try:
                if golbal_break == True:
                    self.logger.log(message='Fatched Data within the Published Date',
                                    category='INFO')
                    self.driver.quit()
                    self.logger.log(message='quit th driver.',
                                    category='INFO')
                    return
                self.logger.log(message='working url.',
                                category='INFO')
                fn.load_page(self.driver, url=URL)
                self.logger.log(message=f"Webpage loaded successfully.",
                                category='INFO')
            except Exception as e:
                scrape_retries -= 1
                self.logger.log(message="Page could not be loaded. TERMINATING SCRIPT.",
                                category='CRITICAL', exception=e)

            time.sleep(5)
            # Going to start page
            for i in range(start_page - 1):
                self.goto_next_page()

            self.parse_table()
        except Exception as e:
            self.logger.log(message=f"Exception while running script.",
                            category='ERROR', exception=e)
            scrape_retries -= 1

        self.driver.quit()

        if not scrape_complete and scrape_retries >= 0:
            self.main(self.pages_parsed + 1)

    def goto_next_page(self):
        global scraped_pages
        try:
            next_page_button = WebDriverWait(self.driver, timeout=5).until(
                EC.presence_of_element_located(
                    (By.XPATH, "//div[@class='v-data-footer__icons-after']//button"))
            )
            self.driver.execute_script("arguments[0].click();", next_page_button)
            scraped_pages += 200
            # Moving to the next page after page has been parsed
            self.pages_parsed += 1
            return True
        except:
            return False

    def parse_table(self):
        global scrape_retries, scrape_complete, golbal_break, scraped_pages
        MAX_RETRIES = 2
        row_index = 0
        retries = MAX_RETRIES
        time.sleep(3)
        table_rows = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_all_elements_located(
                (By.XPATH, "//div[@class='v-data-iterator bda-results-panel']/div[@class='row']"))
        )
        logger.log(f"Parsed rows: {len(table_rows)}.", category='INFO')

        # Parsing through all rows in the current page
        while row_index < len(table_rows):
            # scraped_pages+=1
            if golbal_break == True:
                self.logger.log(message='Fatched Data within the Published Date',
                                category='INFO')
                return
            try:
                # Initializing tender object
                self.td = bigclass.Tenders(WEB_URL_NAME)
                self.td.data['published_date'] = fn.get_dwt()
                self.set_static_values()
                self.logger.log(message='self.set_static_values',
                                category='INFO')

                date_in_range = False
                # Collecting fields that are available in table and #move to details page

                # incase data in first page table use table_rows[row_index] instend of self.driver
                self.td.data['documents'] = url = WebDriverWait(table_rows[row_index], timeout=10).until(
                    EC.presence_of_element_located(
                        (By.XPATH, ".//a"))).get_attribute('href')

                self.logger.log(message=f'Url {url}',
                                category='INFO')

                cpv_element = WebDriverWait(table_rows[row_index], timeout=10).until(
                    EC.presence_of_element_located(
                        (By.XPATH, ".//div[@title='Category (CPV code)']/following-sibling::div")))
                cpv_text = self.driver.execute_script("return arguments[0].textContent;",
                                                      cpv_element).strip()
                # Extract the CPV code using a regular expression
                self.td.data['cpv_codes'] = re.search(r'\((\d+)\)', cpv_text).group(1)
                self.logger.log(message=f'cpv_codes {self.td.data['cpv_codes']}',
                                category='INFO')

                details_page = self.tander_details_page(url=url)

                '''change the below code to based on main page and the details page data available'''

                date_in_range = self.parse_date()
                if date_in_range:
                    try:
                        description = self.driver.find_element(By.XPATH,
                                                               "//div[@class='v-list-item__content']//div[@title='Description']/following-sibling::div")
                        self.td.data['description'] = self.driver.execute_script("return arguments[0].textContent;",
                                                                                 description).strip()
                        self.logger.log(
                            message=f'Successfully scraped Description field: {self.td.data['description']}',
                            category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping Description field.',
                                        category='ERROR', exception=e)

                    try:
                        reference_no = self.driver.find_element(By.XPATH,
                                                                "//div[@class='v-list-item__content']//div[@title='Reference number']/following-sibling::div")
                        self.td.data['uid'] = self.td.data['tender_no'] = self.driver.execute_script(
                            "return arguments[0].textContent;",
                            reference_no).strip()
                        self.logger.log(
                            message=f'Successfully scraped tender_no field. {self.td.data['tender_no'], self.td.data['uid']}',
                            category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping tender_no field.',
                                        category='ERROR', exception=e)

                    try:
                        tender_title = self.driver.find_element(By.XPATH,
                                                                "//div[@class='v-list-item__content']//div[@title='Title']/following-sibling::div")
                        self.td.data['tender_title'] = self.driver.execute_script("return arguments[0].textContent;",
                                                                                  tender_title).strip()
                        self.logger.log(
                            message=f'Successfully scraped Tender Title field. {self.td.data['tender_title']}',
                            category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping Tender Title field.',
                                        category='ERROR', exception=e)

                    try:
                        closing_date_element = self.driver.find_element(By.XPATH,
                                                                        "//div[@class='v-list-item__content']//div[@title='Submission deadline']/following-sibling::div")
                        raw_closing_date = self.driver.execute_script("return arguments[0].textContent;",
                                                                      closing_date_element).strip().split()[0]
                        closing_date_obj = datetime.strptime(raw_closing_date, "%d/%m/%Y")
                        closing_date = closing_date_obj.strftime("%Y/%m/%d")

                        # Assign the formatted date to your data dictionary
                        self.td.data['closing_date'] = closing_date
                        self.logger.log(
                            message=f'Successfully scraped closing_date field. {self.td.data['closing_date']}',
                            category='DEBUG')
                    except:
                        self.td.data['closing_date'] = fn.date_after_n_months(6,
                                                                              fn.get_dwt())  # Use only if mentioned in the document
                        self.logger.log(message='Error scraping closing_date field.',
                                        category='ERROR')

                    try:
                        authority_name = WebDriverWait(self.driver, timeout=10).until(
                            EC.presence_of_element_located((By.XPATH,
                                                            "//div[@class='v-list-item__content']//div[@title='Organisation']/following-sibling::div")))
                        self.td.data['authority_name'] = self.driver.execute_script("return arguments[0].textContent;",
                                                                                    authority_name).strip()
                        self.logger.log(
                            message=f'Successfully scraped authority_name field. {self.td.data['authority_name']}',
                            category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping authority_name field.',
                                        category='ERROR', exception=e)

                    # Cleaning and Storing Data
                    self.clean_data()
                    self.json_saver.update(self.td.data)
                    self.logger.log(message=f'Document data added to csv.',
                                    category='INFO')

                    self.total_scraped += 1
                    self.logger.log(
                        message=f"Documents scraped in this session: {self.total_scraped}. Current Page: {self.pages_parsed + 1}",
                        category='INFO')

                row_index += 1
                retries = MAX_RETRIES
                self.clear_extra_tabs()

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

        self.logger.log(message=f"Pages parsed: {self.pages_parsed}",
                        category='INFO')
        if self.goto_next_page():
            self.parse_table()
            scrape_retries = 1
        else:
            scrape_complete = True

    def parse_date(self, row=None):
        global date_matched_retry, golbal_break
        try:
            published_date = WebDriverWait(self.driver, timeout=60).until(
                EC.presence_of_element_located(
                    (By.XPATH,
                     "//div[@class='v-list-item__content']//div[@title='Last dispatched at']/following-sibling::div"))
            ).text.replace('Amended', '').strip()
            logger.log(message=f'Successfully parsed date field. {published_date}', category='INFO')
            published_date = fn.format_date(published_date, EXISTING_DATE_FORMAT)
            in_range = fn.is_date_within_threshold(published_date, START_DAYS_AGO, END_DAYS_AGO)
            if in_range == -1 and date_matched_retry > 100:
                date_matched_retry = 100
                date_matched_retry -= 1
                if date_matched_retry <= 0:
                    golbal_break = True
                self.logger.log(
                    message=f"Published Date '{published_date}' is not within the given threshold, out of date matched count is: {date_matched_retry}")
                return False
            elif in_range != 0:
                self.logger.log(
                    message=f"Published Date '{published_date}' is not within the given threshold")  #, out of date matched count is: {date_matched_retry}")
                date_matched_retry -= 1
                if date_matched_retry <= 0:
                    golbal_break = True

                return False

            self.td.data['original_published_date'] = published_date
            self.logger.log(message='Successfully scraped published_date field.',
                            category='DEBUG')
            return True
        except:
            self.logger.log(message='Could not scrape original_published_date field.',
                            category='WARNING')
            return False

    def tander_details_page(self, row=None, url=None, retries=2):
        try:
            # Open the link in a new tab using JavaScript when href link found
            self.driver.execute_script(f"window.open('{url}', '_blank');")
            self.goto_tab(1)
            return True
        except Exception as e:
            if retries == 0:
                self.logger.log(
                    message=f"Ran out of retries. tander details page isn't loading. TERMINATING SCRIPT.",
                    category='CRITICAL', exception=e)
                self.clear_extra_tabs()
                return False
            else:
                self.logger.log(
                    message=f"Error occurred while parsing tander details page. try agin to load page. retries left: {retries}",
                    category='ERROR', exception=e)
                retries -= 1
                time.sleep(2)
                self.clear_extra_tabs()
                self.tander_details_page(self, row=row, retries=retries)

    def set_static_values(self):
        # Filling in static fields
        self.td.data['tender_type'] = "Live"
        self.td.data['tender_competition'] = "Not-Specified"
        self.td.data['country'] = "Belgium"
        self.td.data['regions'] = "Northern Europe, Europe"
        self.td.data['emd'] = "Refer Documents"
        self.td.data['estimated_cost'] = "Refer Documents"
        self.td.data['funding_agency'] = "Self-Funded"
        self.td.data['address'] = "Belgium"
        self.td.data['telephone'] = "Refer Documents"
        self.td.data['fax_number'] = "Refer Documents"
        self.td.data['email'] = "Refer Documents"
        self.td.data['contact_person'] = "Refer Documents"
        self.td.data['published_date'] = datetime.now().strftime('%Y/%m/%d')

    def clean_data(self):
        # Cleaning data and additional formatting
        try:
            self.td.cleanup(filler='', translate_fields=['authority_name', 'tender_title', 'description', 'email',
                                                         'contact_person', 'address', 'tender_no',
                                                         'uid'])  # 'tender_title','description'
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

