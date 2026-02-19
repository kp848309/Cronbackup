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

URL = "https://info.iub.gov.lv/?withInflections=true&page=1&publicationType2=planning"
WEB_URL_NAME = "iubgov_lv"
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
                                                                  "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/87.0.4280.88 Safari/537.36"])  # '--headless','--ignore-certificate-errors','--allow-running-insecure-content','--disable-web-security','--log-level=3' ## when script final make it headless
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
                    (By.XPATH, "//div[@class='pvs-tabulator-pagination-buttons gap-2']/a[3]"))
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
                (By.XPATH, "//table[@class='pvs-table table-bordered normal']/tbody/tr"))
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
                url = WebDriverWait(table_rows[row_index], timeout=10).until(
                    EC.presence_of_element_located(
                        (By.XPATH, ".//td[3]//a")))

                details_page = self.tander_details_page(url=url)

                '''change the below code to based on main page and the details page data available'''

                date_in_range = self.parse_date()
                if date_in_range:

                    try:
                        authority_element = WebDriverWait(self.driver, timeout=10).until(
                            EC.presence_of_element_located(
                                (By.XPATH,
                                 "//div[@id='collapse-id-2']//div[@class='accordion-body']//div[1]//h6/following-sibling::div")
                            )
                        )

                        self.td.data['authority_name'] = self.driver.execute_script("return arguments[0].textContent;",
                                                                                    authority_element).strip()
                        self.logger.log(
                            message=f'Successfully scraped authority name field {self.td.data['authority_name']}.',
                            category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping authority name field.',
                                        category='ERROR', exception=e)

                    try:
                        telephone_element = self.driver.find_element(By.XPATH,
                                                                     "//div[@id='collapse-id-2']//div[@class='accordion-body']//div[12]//h6/following-sibling::div")
                        telephone_combine = self.driver.execute_script("return arguments[0].textContent;",
                                                                       telephone_element).strip()

                        telephone_regex = r"\+?\d{1,4}[\s\-/]?\(?\d{1,4}\)?[\s\-/]?\d{2,4}[\s\-/]?\d{2,4}[\s\-/]?\d{2,4}"
                        email_regex = r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"

                        # Initialize variables
                        self.td.data['telephone'] = None
                        self.td.data['email'] = None
                        self.td.data['contact_person'] = None

                        telephone_match = re.search(telephone_regex, telephone_combine)
                        if telephone_match:
                            self.td.data['telephone'] = telephone_match.group(0)

                        email_match = re.search(email_regex, telephone_combine)
                        if email_match:
                            self.td.data['email'] = email_match.group(0)

                        contact_person_parts = telephone_combine
                        if self.td.data['telephone']:
                            contact_person_parts = contact_person_parts.replace(self.td.data['telephone'],
                                                                                '').strip()
                        if self.td.data['email']:
                            contact_person_parts = contact_person_parts.replace(self.td.data['email'], '').strip()

                        self.td.data['contact_person'] = contact_person_parts.strip()

                        self.logger.log(message=f'Successfully scraped telephone field. {self.td.data["telephone"]}',
                                        category='DEBUG')
                        self.logger.log(message=f'Successfully scraped email field. {self.td.data["email"]}',
                                        category='DEBUG')
                        self.logger.log(
                            message=f'Successfully scraped contact person field. {self.td.data["contact_person"]}',
                            category='DEBUG')

                    except Exception as e:
                        self.logger.log(message='Error scraping telephone, email, and contact_person field.',
                                        category='ERROR', exception=e)

                    try:
                        tender_title_element = self.driver.find_element(By.XPATH,
                                                                        "//div[@id='collapse-id-3']//div[@class='accordion-body']//div[1]//h6/following-sibling::div")
                        self.td.data['tender_title'] = self.driver.execute_script("return arguments[0].textContent;",
                                                                                  tender_title_element).strip()
                        self.logger.log(message='Successfully scraped tender_title field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping tender_title field.',
                                        category='ERROR', exception=e)

                    try:
                        description_element = self.driver.find_element(By.XPATH,
                                                                       "//div[@id='collapse-id-3']//div[@class='accordion-body']//div[2]//h6/following-sibling::div")
                        self.td.data['description'] = self.driver.execute_script("return arguments[0].textContent;",
                                                                                 description_element).strip()
                        self.logger.log(message='Successfully scraped description field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping description field.',
                                        category='ERROR', exception=e)

                    try:
                        cpv_element = self.driver.find_element(By.XPATH,
                                                               "//h6[contains(text(), 'CPV galvenais kods')]/following-sibling::div")
                        cpv_code = self.driver.execute_script("return arguments[0].textContent;", cpv_element).strip()
                        self.td.data['cpv_codes'] = cpv_code
                        self.logger.log(message='Successfully scraped cpv codes field.', category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping cpv codes field.', category='ERROR', exception=e)

                    try:
                        # Initialize variables to store the values
                        country = None
                        city = None
                        postal_index = None
                        street = None

                        # Locate all h6 elements within the target div
                        h6_elements = self.driver.find_elements(By.XPATH,
                                                                "//div[@id='collapse-id-2']//div[@class='accordion-body']//h6")

                        # Loop through each h6 element
                        for h6 in h6_elements:
                            # Get the text of the h6 element
                            title = self.driver.execute_script("return arguments[0].textContent;", h6).strip()

                            # Check for specific titles and store the sibling div text in the respective variable
                            if title == "Organizācijas valsts":
                                sibling_div = h6.find_element(By.XPATH, "./following-sibling::div")
                                country = self.driver.execute_script("return arguments[0].textContent;",
                                                                     sibling_div).strip()
                            elif title == "Organizācijas pilsēta":
                                sibling_div = h6.find_element(By.XPATH, "./following-sibling::div")
                                city = self.driver.execute_script("return arguments[0].textContent;",
                                                                  sibling_div).strip()
                            elif title == "Organizācijas pasta indekss":
                                sibling_div = h6.find_element(By.XPATH, "./following-sibling::div")
                                postal_index = self.driver.execute_script("return arguments[0].textContent;",
                                                                          sibling_div).strip()
                            elif title == "Organizācijas iela":
                                sibling_div = h6.find_element(By.XPATH, "./following-sibling::div")
                                street = self.driver.execute_script("return arguments[0].textContent;",
                                                                    sibling_div).strip()
                        self.td.data['address'] = city + ', ' + street + ', ' + postal_index + ', ' + country
                        self.logger.log(message=f'Successfully scraped address field {self.td.data['address']}.',
                                        category='DEBUG')
                    except Exception as e:
                        print(f"An error occurred: {e}")

                    try:
                        # Locate all h6 elements within the target div
                        estimated_elements = self.driver.find_elements(By.XPATH,
                                                                       "//div[@id='collapse-id-5']//div[@class='accordion-body']//h6")

                        # Loop through each h6 element
                        for estimated in estimated_elements:
                            # Get the text of the h6 element
                            estimated_text = self.driver.execute_script("return arguments[0].textContent;",
                                                                        estimated).strip()

                            # Check for specific titles and store the sibling div text in the respective variable
                            if estimated_text == "Paredzamā vērtība":
                                sibling_div = estimated.find_element(By.XPATH, "./following-sibling::div")
                                estimated_cost = self.driver.execute_script("return arguments[0].textContent;",
                                                                            sibling_div).strip()
                                # Check if the value is empty or "Nav"
                                if estimated_cost == 'Nav':
                                    self.td.data['estimated_cost'] = 'Refer Documents'
                                else:
                                    self.td.data['estimated_cost'] = estimated_cost

                                self.logger.log(
                                    message=f'Successfully scraped estimated_cost field {self.td.data['estimated_cost']}.',
                                    category='DEBUG')
                                break
                    except Exception as e:
                        self.logger.log('Error scraping estimated_cost field.')

                    # Cleaning and Storing Data
                    self.clean_data()
                    self.json_saver.update(self.td.data)
                    self.logger.log(message=f'Document data added to csv.{self.td.data}', category='INFO')

                    self.total_scraped += 1
                    self.logger.log(
                        message=f"Documents scraped in this session: {self.total_scraped}. Current Page: {self.pages_parsed + 1}",
                        category='INFO')

                # self.backpage_setup()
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
                    (By.XPATH, "//h6[normalize-space()='Publicēts']/following-sibling::div"))
            ).text.strip()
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
            self.driver.execute_script("arguments[0].click();", url)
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
        self.td.data['country'] = "Latvia"
        self.td.data['regions'] = "Baltic, Northern Europe, Europe"
        self.td.data['emd'] = "Refer Documents"
        self.td.data['estimated_cost'] = "Refer Documents"
        self.td.data['funding_agency'] = "Self-Funded"
        self.td.data['documents'] = "https://info.iub.gov.lv/?withInflections=true&page=1&publicationType2=planning"
        self.td.data['published_date'] = datetime.now().strftime('%Y/%m/%d')

    def clean_data(self):
        # Cleaning data and additional formatting
        try:
            self.td.cleanup(filler='', translate_fields=['authority_name', 'tender_title', 'description', 'email',
                                                         'contact_person', 'address'])  # 'tender_title','description'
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


class CA_Scraper:
    def __init__(self):
        self.total_scraped = 0
        self.pages_parsed = 0
        self.logger = logger

        # Ignoring all warnings from modules
        warnings.filterwarnings("ignore", category=FutureWarning)

        # Suppress all logs below ERROR level
        logging.basicConfig(level=logging.ERROR)

        self.logger.log(
            f"Starting data fetching between dates CA {self.date_after_n_days(START_DAYS_AGO, '%d/%m/%Y')} to {self.date_after_n_days(END_DAYS_AGO, '%d/%m/%Y')}.",
            category='INFO')
        self.json_saver = output_json.DataSaver(SCRIPT_NAME, fields=config.CA_FIELDS)

        self.main()

        # Save any unsaved data to json
        self.json_saver.save_to_json()
        self.logger.log(f"All data stored as JSON CA. SCRAPED {self.total_scraped} documents.",
                        category='INFO')

    def main(self, start_page=START_PAGE):
        global scrape_retries, golbal_break_ca
        try:
            # Setting up the chromedriver
            try:
                self.driver = fn.init_chrome_driver(
                    options_list=['--headless',
                                  "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/87.0.4280.88 Safari/537.36"])  # '--headless','--ignore-certificate-errors','--allow-running-insecure-content','--disable-web-security','--log-level=3' ## when script final make it headless
                self.driver.maximize_window()
                self.logger.log(message=f"Initialized chromedriver CA.",
                                category='INFO')
            except Exception as e:
                scrape_retries -= 1
                self.logger.log(message="Chromedriver could not be initialized. TERMINATING SCRIPT.",
                                category='CRITICAL', exception=e)

            # Loading website
            try:
                if golbal_break_ca == True:
                    self.logger.log(message='Fatched Data within the Published Date',
                                    category='INFO')
                    self.driver.quit()
                    return
                fn.load_page(self.driver, url=URL)
                self.logger.log(message=f"Webpage loaded successfully.",
                                category='INFO')
            except Exception as e:
                scrape_retries -= 1
                self.logger.log(message="Page could not be loaded. TERMINATING SCRIPT.",
                                category='CRITICAL', exception=e)

            time.sleep(5)
            self.logger.log(message='Going to start page.',
                            category='INFO')
            # Going to start page
            for i in range(start_page - 1):
                self.goto_next_page()
            self.logger.log(message='Check the parse table() work.',
                            category='INFO')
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
                    (By.XPATH, "//div[@class='pvs-tabulator-pagination-buttons gap-2']/a[3]"))
            )
            self.driver.execute_script("arguments[0].click();", next_page_button)
            scraped_pages += 200
            # Moving to the next page after page has been parsed
            self.pages_parsed += 1
            return True
        except:
            return False

    def parse_table(self):
        global scrape_retries, scrape_complete, golbal_break_ca, scraped_pages
        MAX_RETRIES = 2
        row_index = 0
        retries = MAX_RETRIES
        time.sleep(3)
        table_rows = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_all_elements_located(
                (By.XPATH, "//table[@class='pvs-table table-bordered normal']/tbody/tr"))
        )
        logger.log(f"Parsed rows: {len(table_rows)}.", category='INFO')

        # Parsing through all rows in the current page
        while row_index < len(table_rows):
            # scraped_pages+=1
            if golbal_break_ca == True:
                self.logger.log(message='Fatched Data within the Published Date',
                                category='INFO')
                return
            try:
                # Initializing tender object
                self.ca = bigclass.ContractAwards(WEB_URL_NAME)
                self.ca.data['original_awards_publish_date'] = fn.get_dwt()
                self.set_static_values()

                date_in_range = False
                # Collecting fields that are available in table and #move to details page

                # incase data in first page table use table_rows[row_index] instend of self.driver
                url = WebDriverWait(table_rows[row_index], timeout=10).until(
                    EC.presence_of_element_located(
                        (By.XPATH, ".//td[3]//a")))

                try:
                    contractor_details = WebDriverWait(self.driver, timeout=10).until(
                        EC.presence_of_element_located((By.XPATH, ".//td[4]/div"))
                    )
                    self.ca.data['contractor_details'] = self.driver.execute_script("return arguments[0].textContent;",
                                                                                    contractor_details).strip()
                    self.logger.log(message='Successfully scraped contractor_details field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping contractor_details field.',
                                    category='ERROR', exception=e)

                details_page = self.tander_details_page(url=url)

                '''change the below code to based on main page and the details page data available'''
                date_in_range = self.parse_date()
                if date_in_range:

                    try:
                        authority_element = WebDriverWait(self.driver, timeout=10).until(
                            EC.presence_of_element_located(
                                (By.XPATH,
                                 "//div[@id='collapse-id-2']//div[@class='accordion-body']//div[1]//h6/following-sibling::div")
                            )
                        )

                        self.ca.data['org_name'] = self.driver.execute_script("return arguments[0].textContent;",
                                                                              authority_element).strip()
                        self.logger.log(
                            message=f'Successfully scraped org_name field {self.ca.data['org_name']}.',
                            category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping org_name field.',
                                        category='ERROR', exception=e)

                    try:
                        telephone_element = self.driver.find_element(By.XPATH,
                                                                     "//div[@id='collapse-id-2']//div[@class='accordion-body']//div[12]//h6/following-sibling::div")
                        telephone_combine = self.driver.execute_script("return arguments[0].textContent;",
                                                                       telephone_element).strip()

                        telephone_regex = r"\+?\d{1,4}[\s\-/]?\(?\d{1,4}\)?[\s\-/]?\d{2,4}[\s\-/]?\d{2,4}[\s\-/]?\d{2,4}"
                        email_regex = r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"

                        # Initialize variables
                        self.ca.data['telephone_no'] = None
                        self.ca.data['email'] = None
                        self.ca.data['contact_person'] = None

                        telephone_match = re.search(telephone_regex, telephone_combine)
                        if telephone_match:
                            self.ca.data['telephone_no'] = telephone_match.group(0)

                        email_match = re.search(email_regex, telephone_combine)
                        if email_match:
                            self.ca.data['email'] = email_match.group(0)

                        contact_person_parts = telephone_combine
                        if self.ca.data['telephone_no']:
                            contact_person_parts = contact_person_parts.replace(self.ca.data['telephone_no'],
                                                                                '').strip()
                        if self.ca.data['email']:
                            contact_person_parts = contact_person_parts.replace(self.ca.data['email'], '').strip()

                        self.ca.data['contact_person'] = contact_person_parts.strip()

                        self.logger.log(message=f'Successfully scraped telephone field. {self.ca.data["telephone_no"]}',
                                        category='DEBUG')
                        self.logger.log(message=f'Successfully scraped email field. {self.ca.data["email"]}',
                                        category='DEBUG')
                        self.logger.log(
                            message=f'Successfully scraped contact person field. {self.ca.data["contact_person"]}',
                            category='DEBUG')

                    except Exception as e:
                        self.logger.log(message='Error scraping telephone, email, and contact_person field.',
                                        category='ERROR', exception=e)

                    try:
                        tender_title_element = self.driver.find_element(By.XPATH,
                                                                        "//div[@id='collapse-id-4']//div[@class='accordion-body']//div[1]//h6/following-sibling::div")
                        self.ca.data['title'] = self.driver.execute_script("return arguments[0].textContent;",
                                                                           tender_title_element).strip()
                        self.logger.log(message='Successfully scraped title field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping title field.',
                                        category='ERROR', exception=e)

                    try:
                        tender_no = self.driver.find_element(By.XPATH,
                                                             "//div[@id='collapse-id-3']//div[@class='accordion-body']//div[1]//h6/following-sibling::div")
                        self.ca.data['tender_notice_no'] = self.ca.data['uid'] = self.driver.execute_script(
                            "return arguments[0].textContent;",
                            tender_no).strip()
                        self.logger.log(message='Successfully scraped tender_notice_no field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping tender_notice_no field.',
                                        category='ERROR', exception=e)

                    try:
                        description_element = self.driver.find_element(By.XPATH,
                                                                       "//div[@id='collapse-id-4']//div[@class='accordion-body']//div[2]//h6/following-sibling::div")
                        self.ca.data['description'] = self.driver.execute_script("return arguments[0].textContent;",
                                                                                 description_element).strip()
                        self.logger.log(message='Successfully scraped description field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping description field.',
                                        category='ERROR', exception=e)

                    try:
                        cpv_element = self.driver.find_element(By.XPATH,
                                                               "//h6[contains(text(), 'CPV galvenais kods')]/following-sibling::div")
                        cpv_code = self.driver.execute_script("return arguments[0].textContent;", cpv_element).strip()
                        self.ca.data['cpv_codes'] = cpv_code
                        self.logger.log(message='Successfully scraped cpv codes field.', category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping cpv codes field.', category='ERROR', exception=e)

                    try:
                        # Initialize variables to store the values
                        country = None
                        city = None
                        postal_index = None
                        street = None

                        # Locate all h6 elements within the target div
                        h6_elements = self.driver.find_elements(By.XPATH,
                                                                "//div[@id='collapse-id-2']//div[@class='accordion-body']//h6")

                        # Loop through each h6 element
                        for h6 in h6_elements:
                            # Get the text of the h6 element
                            title = self.driver.execute_script("return arguments[0].textContent;", h6).strip()

                            # Check for specific titles and store the sibling div text in the respective variable
                            if title == "Organizācijas valsts":
                                sibling_div = h6.find_element(By.XPATH, "./following-sibling::div")
                                country = self.driver.execute_script("return arguments[0].textContent;",
                                                                     sibling_div).strip()
                            elif title == "Organizācijas pilsēta":
                                sibling_div = h6.find_element(By.XPATH, "./following-sibling::div")
                                city = self.driver.execute_script("return arguments[0].textContent;",
                                                                  sibling_div).strip()
                            elif title == "Organizācijas pasta indekss":
                                sibling_div = h6.find_element(By.XPATH, "./following-sibling::div")
                                postal_index = self.driver.execute_script("return arguments[0].textContent;",
                                                                          sibling_div).strip()
                            elif title == "Organizācijas iela":
                                sibling_div = h6.find_element(By.XPATH, "./following-sibling::div")
                                street = self.driver.execute_script("return arguments[0].textContent;",
                                                                    sibling_div).strip()
                        self.ca.data['org_address'] = city + ', ' + street + ', ' + postal_index + ', ' + country
                        self.logger.log(message=f'Successfully scraped address field {self.ca.data['org_address']}.',
                                        category='DEBUG')
                    except Exception as e:
                        print(f"An error occurred: {e}")

                    # Cleaning and Storing Data
                    self.clean_data()
                    self.json_saver.update(self.ca.data)
                    self.logger.log(message=f'Document data added to csv.',
                                    category='INFO')

                    self.total_scraped += 1
                    self.logger.log(
                        message=f"Documents scraped in this session: {self.total_scraped}. Current Page: {self.pages_parsed + 1}",
                        category='INFO')

                # self.backpage_setup()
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
        global date_matched_retry, golbal_break_ca
        try:
            try:
                published_date = WebDriverWait(self.driver, timeout=60).until(
                    EC.presence_of_element_located(
                        (By.XPATH, "//h6[normalize-space()='Publicēts']/following-sibling::div"))
                ).text.replace('Amended', '').strip()
                logger.log(message=f'Successfully parsed date field. {published_date}', category='INFO')
            except TimeoutException:
                published_date_element = WebDriverWait(self.driver, timeout=60).until(
                    EC.presence_of_element_located(
                        (By.XPATH, "//section[@class='heading']//section[@class='container']//p"))
                ).text.strip()
                published_date = published_date_element.split(':')[1]
                logger.log(message=f'Successfully parsed date field. {published_date}', category='INFO')

            published_date = fn.format_date(published_date, EXISTING_DATE_FORMAT)
            in_range = fn.is_date_within_threshold(published_date, START_DAYS_AGO, END_DAYS_AGO)
            if in_range == -1 and date_matched_retry > 100:
                date_matched_retry = 100
                date_matched_retry -= 1
                if date_matched_retry <= 0:
                    golbal_break_ca = True
                self.logger.log(
                    message=f"Published Date '{published_date}' is not within the given threshold, out of date matched count is: {date_matched_retry}")
                return False
            elif in_range != 0:
                self.logger.log(
                    message=f"Published Date '{published_date}' is not within the given threshold")  # , out of date matched count is: {date_matched_retry}")
                date_matched_retry -= 1
                if date_matched_retry <= 0:
                    golbal_break_ca = True

                return False

            self.ca.data['original_awards_publish_date'] = published_date
            self.logger.log(message='Successfully scraped published_date field.',
                            category='DEBUG')
            return True
        except:
            self.logger.log(message='Could not scrape original_awards_publish_date field.',
                            category='WARNING')
            return False

    def tander_details_page(self, row=None, url=None, retries=2):
        try:
            # Open the link in a new tab using JavaScript when href link found
            self.driver.execute_script("arguments[0].click();", url)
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
        self.ca.data['project_location'] = "Latvia"
        self.ca.data['regions'] = "Baltic, Northern Europe, Europe"
        self.ca.data['funding_agency'] = "Self-Funded"
        self.ca.data['documents'] = "https://info.iub.gov.lv/?withInflections=true&page=1&publicationType2=result"
        self.ca.data['awards_published_date'] = datetime.now().strftime('%Y/%m/%d')

    def clean_data(self):
        # Cleaning data and additional formatting
        try:
            self.ca.cleanup(filler='', translate_fields=['org_name', 'title', 'description', 'email',
                                                         'contact_person', 'org_address',
                                                         'contractor_details'])  # 'tender_title','description'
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
        formatted_date = previous_date.strftime(date_str)
        return formatted_date


if __name__ == '__main__':
    try:
        Scraper()
        SCRIPT_NAME = "CA_" + WEB_URL_NAME
        URL = "https://info.iub.gov.lv/?withInflections=true&page=1&publicationType2=result"
        CA_Scraper()
    except Exception as e:
        logger.log(message="Error while running script.",
                   category='ERROR', exception=e)
