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

URL = "https://www.panamacompra.gob.pa/Inicio/#/cotizaciones-en-linea/cotizaciones-en-linea"
WEB_URL_NAME = "panamacompra_PA"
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

logger = logs.Logging(SCRIPT_NAME)


class Scraper:
    def __init__(self):
        self.total_scraped = 0
        self.pages_parsed = 0
        self.logger = logger
        self.published_from_date = (datetime.now() - timedelta(days=START_DAYS_AGO)).strftime('%d-%m-%Y')
        self.published_to_date = (datetime.now() - timedelta(days=END_DAYS_AGO)).strftime('%d-%m-%Y')
        self.logger.log(
            f"Starting data fetching between dates {self.published_from_date} to {self.published_to_date}.",
            category='INFO')

        warnings.filterwarnings("ignore", category=FutureWarning)

        logging.basicConfig(level=logging.ERROR)

        self.logger.log(
            f"Starting data fetching between dates {self.date_after_n_days(START_DAYS_AGO, '%Y-%m-%d')} to {self.date_after_n_days(END_DAYS_AGO, '%Y-%m-%d')}.",
            category='INFO')
        self.json_saver = output_json.DataSaver(SCRIPT_NAME, fields=config.TD_FIELDS)

        self.driver = None
        self.main()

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

            self.search_setup()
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
                    (By.XPATH, "//a[@aria-label='Next' and @class='page-link']"))
            )

            # Check if the button is disabled
            if 'aria-disabled' in next_page_button.get_attribute('outerHTML'):
                return False

            # If the button is not disabled, click it
            self.driver.execute_script("arguments[0].click();", next_page_button)
            scraped_pages += 200
            # Moving to the next page after the page has been parsed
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
                (By.XPATH, "//div[@class='table-responsive']//table//tbody//tr"))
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

                # Extract Tender Number
                try:
                    tender_no = WebDriverWait(table_rows[row_index], timeout=10).until(
                        EC.presence_of_element_located(
                            (By.XPATH, ".//td[1]")
                        )
                    )
                    tender_no_text = self.driver.execute_script("return arguments[0].textContent;",
                                                                tender_no).strip()
                    self.td.data['tender_no'] = self.td.data[
                        'uid'] = tender_no_text if tender_no_text else 'Refer Documents'
                    self.logger.log(
                        message=f'Successfully scraped tender_no: {self.td.data['tender_no']}',
                        category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping tender_no field.',
                                    category='ERROR', exception=e)

                # Extract Tender Title
                try:
                    tender_title = WebDriverWait(table_rows[row_index], timeout=10).until(
                        EC.presence_of_element_located(
                            (By.XPATH, ".//td[3]")
                        )
                    )
                    tender_title_text = self.driver.execute_script("return arguments[0].textContent;",
                                                                   tender_title).strip()
                    self.td.data['tender_title'] = tender_title_text if tender_title_text else 'Refer Documents'
                    self.logger.log(message=f'Successfully scraped tender_title: {self.td.data['tender_title']}',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping tender_title field.',
                                    category='ERROR', exception=e)

                # Extract Authority Name
                try:
                    authority_name = WebDriverWait(table_rows[row_index], timeout=10).until(
                        EC.presence_of_element_located(
                            (By.XPATH, ".//td[4]")
                        )
                    )
                    authority_text = self.driver.execute_script("return arguments[0].textContent;",
                                                                authority_name).strip()
                    self.td.data[
                        'authority_name'] = authority_text if authority_text else 'Refer Documents'
                    self.logger.log(
                        message=f'Successfully scraped authority_name: {self.td.data['authority_name']}',
                        category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping authority_name field.',
                                    category='ERROR', exception=e)

                # Extract Original Published Date
                try:
                    published_date_text = WebDriverWait(table_rows[row_index], timeout=10).until(
                        EC.presence_of_element_located(
                            (By.XPATH, ".//td[6]")
                        )
                    )
                    published_date = self.driver.execute_script("return arguments[0].textContent;",
                                                                published_date_text).strip()
                    logger.log(f"Text is original:{published_date}")
                    parsed_date = published_date.split()[0]
                    self.logger.log(message=f'Successfully scraped published date: {parsed_date}', )
                    # Convert the scraped date to a datetime object
                    parsed_date_format = datetime.strptime(parsed_date, "%d-%m-%Y")

                    # Format the date to "2024/12/24"
                    original_published_date = parsed_date_format.strftime("%Y/%m/%d")

                    # Store the formatted date in self.td.data['original_published_date']
                    self.td.data[
                        'original_published_date'] = original_published_date if original_published_date else 'Refer Documents'
                    self.logger.log(
                        message=f'Successfully scraped Original Published Date: {self.td.data['original_published_date']}',
                        category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping Original Published Date field.',
                                    category='ERROR', exception=e)

                self.td.data['documents'] = url = WebDriverWait(table_rows[row_index], timeout=10).until(
                    EC.presence_of_element_located(
                        (By.XPATH, "./td[1]/a"))).get_attribute('href')

                '''change the below code to based on main page and the details page data available'''
                details_page = self.tander_details_page(url=url)
                if details_page:
                    # Extract Description
                    try:
                        table = WebDriverWait(self.driver, timeout=10).until(
                            EC.presence_of_element_located(
                                (By.XPATH,
                                 "//div[@id='printProceso']//div[@class='mb-2'][2]//table[@class='table fs-7']")
                            )
                        )

                        # Now you can extract all rows from the table
                        rows = table.find_elements(By.XPATH, ".//tr")

                        # Initialize variables for the data
                        contact_person = None
                        telephone = None
                        email = None
                        post = None

                        # Iterate through each row and extract the values
                        for i, row in enumerate(rows):
                            # Extracting the th and td elements
                            th = row.find_element(By.XPATH, ".//th").text.strip()  # Get the header (Name, Post, etc.)
                            td = row.find_element(By.XPATH,
                                                  ".//td").text.strip()  # Get the value (Mariela Cochez, Quoter, etc.)

                            # Assign values to the respective variables based on row index
                            if th == 'Nombre':  # The name corresponds to the contact person
                                contact_person = td
                            elif th == 'Cargo':
                                post = td
                            elif th == 'Teléfono':  # Phone corresponds to the telephone number
                                telephone = td
                            elif th == 'Correo electrónico':  # Email corresponds to the email address (without the extra space)
                                email = td
                            self.td.data[
                                'contact_person'] = f"{contact_person} , {post}" if contact_person else 'Refer Documents'
                            self.td.data['telephone'] = telephone if telephone else 'Refer Documents'
                            self.td.data['email'] = email if email else 'Refer Documents'
                            self.logger.log(message=f'Successfully scraped {th}: {td}', category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping description field.',
                                        category='ERROR', exception=e)

                    # Extract Address
                    try:
                        table_address = WebDriverWait(self.driver, timeout=10).until(
                            EC.presence_of_element_located(
                                (By.XPATH,
                                 "//div[@id='printProceso']//div[@class='mb-2'][3]//table[@class='table fs-7']")
                            )
                        )

                        # Now you can extract all rows from the table
                        rows_address = table_address.find_elements(By.XPATH, ".//tr")

                        # Initialize variables for the data
                        dependency = None
                        purchasing_unit = None
                        purchasing_address = None
                        province = None

                        # Iterate through each row and extract the values
                        for i, row in enumerate(rows_address):
                            # Extracting the th and td elements
                            th = row.find_element(By.XPATH, ".//th").text.strip()  # Get the header (Name, Post, etc.)
                            td = row.find_element(By.XPATH,
                                                  ".//td").text.strip()  # Get the value (Mariela Cochez, Quoter, etc.)

                            # Assign values to the respective variables based on row index
                            if th == 'Dependencia':  # The name corresponds to the contact person
                                dependency = td
                            elif th == 'Unidad de Compra':  # Phone corresponds to the telephone number
                                purchasing_unit = td
                            elif th == 'Provincia':  # Email corresponds to the email address
                                province = td
                            elif th == 'Dirección de la unidad de compra':  # Email corresponds to the email address
                                purchasing_address = td
                            address = f"{dependency}, {purchasing_unit}, {purchasing_address}, {province}"
                            self.td.data['address'] = address if address else 'Refer Documents'
                            self.logger.log(message=f'Successfully scraped {th}: {td}', category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping address field.',
                                        category='ERROR', exception=e)

                    # Extract Description, Closing date, Estimated Cost
                    try:
                        table_description = WebDriverWait(self.driver, timeout=10).until(
                            EC.presence_of_element_located(
                                (By.XPATH,
                                 "//div[@id='printProceso']//div[@class='mb-2'][4]//table[@class='table fs-7']")
                            )
                        )

                        # Now you can extract all rows from the table
                        rows_address = table_description.find_elements(By.XPATH, ".//tr")

                        # Initialize variables for the data
                        formatted_date = None
                        formatted_description = None
                        estimated_cost = None

                        # Iterate through each row and extract the values
                        for i, row in enumerate(rows_address):
                            # Extracting the th and td elements
                            th = row.find_element(By.XPATH,
                                                  ".//th").text.strip()  # Get the header (Name, Post, etc.)
                            td = row.find_element(By.XPATH,
                                                  ".//td").text.strip()  # Get the value (Mariela Cochez, Quoter, etc.)

                            # Assign values to the respective variables based on row index
                            if th == 'Fecha y hora presentación de cotizaciones':  # The name corresponds to the contact person
                                closing_date = td
                                # Extract the ending date from the string (last part after "a")
                                end_date_str = closing_date.split(" a ")[-1]

                                # Convert it to a datetime object
                                end_date = datetime.strptime(end_date_str, "%d-%m-%Y")

                                # Format the date as "2025/02/20"
                                formatted_date = end_date.strftime("%Y/%m/%d")
                            elif th == 'Descripción':  # Phone corresponds to the telephone number
                                description = td
                                # Remove the newline characters and replace with space
                                formatted_description = description.replace("\n", " ")
                            elif th == 'Precio estimado':  # Email corresponds to the email address
                                estimated_cost = td
                            self.td.data[
                                'closing_date'] = formatted_date if formatted_date else 'Refer Documents'
                            self.td.data[
                                'description'] = formatted_description if formatted_description else 'Refer Documents'
                            self.td.data['estimated_cost'] = estimated_cost if estimated_cost else 'Refer Documents'
                            self.logger.log(message=f'Successfully scraped {th}: {td}', category='DEBUG')
                    except Exception as e:
                        self.td.data['closing_date'] = fn.date_after_n_months(6,
                                                                              fn.get_dwt())  # Use only if mentioned in the document
                        self.logger.log(message='Error scraping description, closing_date, estimated_cost field.',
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
                    (By.XPATH, "//div[@class='table-responsive']//table//tbody//tr/td[6]/a"))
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
        self.td.data['country'] = "Panama"
        self.td.data['regions'] = "Central America, America"
        self.td.data['emd'] = "Refer Documents"
        self.td.data['estimated_cost'] = "Refer Documents"
        self.td.data['funding_agency'] = "Self-Funded"
        self.td.data['fax_number'] = "Refer Documents"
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

    def search_setup(self):
        time.sleep(5)
        """Sets search criteria on the site, including notice type and date range."""
        try:
            # Wait for the input element to be present
            from_input_element = WebDriverWait(self.driver, timeout=60).until(
                EC.presence_of_element_located(
                    (By.XPATH, "//input[@id='fd']"))
            )
            logger.log(f"Locate the input element with id 'fd'.", category='INFO')
            self.driver.execute_script("arguments[0].removeAttribute('readonly');", from_input_element)
            self.driver.execute_script("arguments[0].removeAttribute('disabled');", from_input_element)
            # Clear any existing value and enter the desired date with time
            from_input_element.clear()
            logger.log(f"Locate the element with clear existing value", category='INFO')
            from_input_element.send_keys(self.published_from_date)
            logger.log(f"Send key of published from date", category='INFO')

            # Wait for the input element to be present
            to_input_element = WebDriverWait(self.driver, timeout=60).until(
                EC.presence_of_element_located(
                    (By.XPATH, "//input[@id='fh']"))
            )
            logger.log(f"Locate this input element with id qryId1:val31::content", category='INFO')

            self.driver.execute_script("arguments[0].removeAttribute('readonly');", to_input_element)
            self.driver.execute_script("arguments[0].removeAttribute('disabled');", to_input_element)

            # Clear any existing value and enter the desired date with time
            to_input_element.clear()
            logger.log(f"Locate the element with clear existing value", category='INFO')
            to_input_element.send_keys(self.published_to_date)
            logger.log(f"Send published to date", category='INFO')

            search_button = WebDriverWait(self.driver, timeout=60).until(
                EC.presence_of_element_located(
                    (By.XPATH, "//form[@name='busqueda2']//button[@class='btn btn-blue-dark']"))
            )
            logger.log(f"Locate the button tag with id qryId1::search", category='INFO')
            self.driver.execute_script("arguments[0].click();", search_button)
            logger.log(f"Clicked On Search Button", category='INFO')
            time.sleep(15)

        except TimeoutException as e:
            logger.log("Failed to set search criteria due to timeout.", category='ERROR', exception=e)
            raise
        except Exception as e:
            logger.log("An error occurred while setting search criteria.", category='ERROR', exception=e)
            raise


if __name__ == '__main__':
    try:
        Scraper()
    except Exception as e:
        logger.log(message="Error while running script.",
                   category='ERROR', exception=e)

