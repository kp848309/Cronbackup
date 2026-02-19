import os
import sys
import time
import warnings
import logging
import re

import requests
from PyPDF2 import PdfReader
from deep_translator import GoogleTranslator
from selenium.common import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from datetime import date, datetime, timedelta
from dateutil.relativedelta import relativedelta
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from bidsinfoglobal import functions as fn, output_json, logs, config, bigclass


URL = "https://openprocurement.al/en/tender/list/status_id/1"
WEB_URL_NAME = "openprocurement.al"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = "%Y-%m-%d"
START_DAYS_AGO = 1
END_DAYS_AGO = 0
START_PAGE = 1

scrape_complete = False
scraped_pages = 0
scrape_retries = 1
date_matched_retry = 100000
golbal_break = False

logger = logs.Logging(SCRIPT_NAME)

class Scraper:
    def __init__(self):
        self.total_scraped = 0
        self.pages_parsed = 0
        self.logger = logger
        self.published_from_date = (datetime.now() - timedelta(days=START_DAYS_AGO)).strftime('%Y-%m-%d')
        self.published_to_date = (datetime.now() - timedelta(days=END_DAYS_AGO)).strftime('%Y-%m-%d')

        # Ignoring all warnings from modules
        warnings.filterwarnings("ignore", category=FutureWarning)

        # Suppress all logs below ERROR level
        logging.basicConfig(level=logging.ERROR)

        self.logger.log(
            f"Starting data fetching between dates {self.date_after_n_days(START_DAYS_AGO, '%Y-%m-%d')} to {self.date_after_n_days(END_DAYS_AGO, '%Y-%m-%d')}.",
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
                    return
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
                EC.presence_of_element_located((By.XPATH, "//li/a[text()='next >']"))
            )
            self.driver.execute_script("arguments[0].click();", next_page_button)
            scraped_pages += 200
            self.pages_parsed += 1
            return True
        except:
            return False

    def parse_table(self):
        global scrape_retries, scrape_complete, golbal_break
        MAX_RETRIES = 2
        row_index = 0
        retries = MAX_RETRIES
        time.sleep(3)
        table_rows = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_all_elements_located((By.XPATH, "//table[@id='results_table']/tbody/tr"))
        )

        while row_index < len(table_rows):
            if golbal_break:
                self.logger.log(message='Fetched Data within the Published Date', category='INFO')
                return

            try:
                self.td = bigclass.Tenders(WEB_URL_NAME)
                self.set_static_values()


                tender_url = WebDriverWait(table_rows[row_index], timeout=10).until(
                    EC.presence_of_element_located((By.XPATH, "./td[2]//a"))
                ).get_attribute('href')

                # Go to the tender details page
                details_page = self.tander_details_page(url=tender_url)
                self.td.data['documents']=tender_url
                table = WebDriverWait(self.driver, timeout=30).until(
                    EC.presence_of_element_located((By.XPATH, ".//table[@class='table']"))
                )


                '''change the below code to based on main page and the details page data available'''

                try:
                    self.td.data['authority_name'] = table.find_element(By.XPATH, ".//tr[2]//td[2]").text.strip()
                    self.logger.log(message='Successfully scraped authority_name field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping authority_name field.',
                                    category='ERROR', exception=e)
                try:
                    self.td.data['tender_title'] = table.find_element(By.XPATH, ".//tr[3]//td[2]").text.strip()
                    self.logger.log(message='Successfully scraped tender_title field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping tender_title field.',
                                    category='ERROR', exception=e)

                try:
                    self.td.data['description'] = table.find_element(By.XPATH, ".//tr[3]//td[2]").text.strip()
                    self.logger.log(message='Successfully scraped description field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping description field.',
                                    category='ERROR', exception=e)

                try:
                    estimated_cost_element = table.find_element(By.XPATH, ".//tr[5]//td[2]").text.strip()
                    withcurrency=estimated_cost_element+" Albania Lek"
                    self.td.data['estimated_cost']=withcurrency
                    self.logger.log(message=f'Successfully scraped estimated_cost field.{withcurrency}',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping estimated_cost field.',
                                    category='ERROR', exception=e)

                try:
                    originaldate = table.find_element(By.XPATH,".//tr[9]//td[2]").text.strip()
                    self.td.data['original_published_date'] = self.convert_date_format(originaldate)
                    self.logger.log(message='Successfully scraped original_published_date field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping original_published_date field.',
                                    category='ERROR', exception=e)

                try:
                    self.td.data['tender_no'] = self.driver.find_element(By.XPATH,
                                                                         ".//tr[4]//td[2]").text.strip()
                    self.logger.log(message='Successfully scraped tender_no field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping tender_no field.',
                                    category='ERROR', exception=e)
                self.td.data['uid'] = self.td.data['tender_no']

                try:
                    closing_date = self.driver.find_element(By.XPATH,
                                                            ".//tr[11]//td[2]").text.strip()
                    self.td.data['closing_date'] = self.convert_date_format(closing_date)
                    self.logger.log(message='Successfully scraped closing_date field.',
                                    category='DEBUG')
                except Exception as e:
                    self.td.data['closing_date'] = fn.date_after_n_months(6,
                                                                          fn.get_dwt())  # Use only if mentioned in the document
                    self.logger.log(message='Error scraping closing_date field.',
                                    category='ERROR', exception=e)
                # self.td.data['documents'] = self.scrape_all_hrefs()
                self.extract_data_from_pdf()

                # Cleaning and Storing Data
                self.clean_data()
                self.json_saver.update(self.td.data)
                self.logger.log(message=f'Document data added to csv.{self.td.data}', category='INFO')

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

        # Moving to the next page after the page has been parsed
        self.pages_parsed += 1
        self.logger.log(message=f"Pages parsed: {self.pages_parsed}", category='INFO')
        if self.goto_next_page():
            self.parse_table()
            scrape_retries = 1
        else:
            scrape_complete = True

    def scrape_all_hrefs(self):
        try:
            table = WebDriverWait(self.driver, timeout=30).until(
                EC.presence_of_element_located((By.XPATH, ".//table[@class='table']"))
            )

            links = table.find_elements(By.XPATH, ".//a[@class='links']")

            hrefs = []
            for link in links:
                href = link.get_attribute('href')
                if href:
                    hrefs.append(href)

            logger.log(f"Scraped links: {hrefs}", category="INFO")
            return hrefs

        except Exception as e:
            logger.log(f"Error scraping links: {e}", category='ERROR', exception=e)
            return []


    def tander_details_page(self, row=None, url=None, retries=2):
        try:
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
                self.driver.close()
                self.driver.switch_to.window(self.driver.window_handles[0])
                logger.log(f"Closed tab and returned to the main page.", category="INFO")

    def extract_data_from_pdf(self):
        try:
            link = WebDriverWait(self.driver, 30).until(
                EC.element_to_be_clickable((By.XPATH, "//a[contains(text(), 'Announcement of Procurement')]"))
            )
            href_url = link.get_attribute('href')
            self.driver.execute_script("window.open(arguments[0], '_blank');", href_url)
            logger.log("Opened 'Documents' link in a new tab.", category="INFO")

            self.goto_tab(-1)
            logger.log("Switched to the new tab.", category="INFO")
            time.sleep(5)

            response = requests.get(href_url)

            if response.status_code == 200:
                with open("temp_pdf.pdf", "wb") as pdf_file:
                    pdf_file.write(response.content)

                reader = PdfReader("temp_pdf.pdf")
                text = ""
                for page in reader.pages:
                    text += page.extract_text()

                tel_match = re.search(
                    r"(Tel/Fax|Tel/Faks|Tel)\s*[:\-]?\s*(\+?\d{1,3}[\s\-]?\(?\d{2,4}\)?[\s\-]?\d{2,4}[\s\-]?\d{2,4})",
                    text)
                email_match = re.search(r"(E-mail)\s*[:\-]?\s*([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,6})", text)

                tel_match1 = re.search(
                    r"(Tel/Fax|Tel/Faks|Tel)\s*(\+?\d{1,3}[\s\-]?\(?\d{2,4}\)?[\s\-]?\d{2,4}[\s\-]?\d{2,4})", text)
                email_match2 = re.search(r"E-mail\s*([A-Za-z0-9._%+-]+@[A-ZaZ0-9.-]+\.[A-Za-z]{2,6})", text)

                #  telephone and email
                if tel_match or tel_match1:
                    self.td.data['telephone'] = tel_match.group(2) if tel_match else tel_match1.group(2)
                    logger.log(f"Tel/Fax: {self.td.data['telephone']}")
                else:
                    self.td.data['telephone'] = "Refer document"
                    logger.log("Couldn't find Tel/Fax.")

                if email_match or email_match2:
                    self.td.data['email'] = email_match.group(2) if email_match else email_match2.group(1)
                    logger.log(f"E-mail: {self.td.data['email']}")
                else:
                    self.td.data['email'] = "Refer document"
                    logger.log("Couldn't find E-mail.")

                # Extract address
                address_match = re.search(
                    r"Adresa\s*[:\-]?\s*(.*?)(?=\s*(Tel|e-mail|web|Fax|Faks|Phone|Email|Website))", text)

                if address_match:
                    self.td.data['address'] = address_match.group(1).strip() + ", Albania"
                    logger.log(f"Address: {self.td.data['address']}")
                else:
                    self.td.data['address'] = "Refer document"
                    logger.log("Couldn't find address in the PDF.")

                # Extract contact person
                person_match = re.search(
                    r"Personi\s*Përgjegjës\s*[:\-]?\s*([A-Za-z\s]+)", text)

                if person_match:
                    self.td.data['contact_person'] = person_match.group(1).strip()
                    logger.log(f"Personi Përgjegjës: {self.td.data['contact_person']}")
                else:
                    self.td.data['contact_person'] = "Refer document"
                    logger.log("Couldn't find Personi Përgjegjës in the PDF.")

            self.clear_extra_tabs()
            logger.log("Closed the new tab and cleared any extra tabs.", category="INFO")

        except Exception as e:
            logger.log(f"Error extracting data from PDF: {e}")
        finally:
            logger.log("Extraction process completed.")

    def set_static_values(self):
        self.td.data['tender_type'] = "Live"
        self.td.data['tender_competition'] = "Not-Specified"
        self.td.data['country'] = "Albania"
        self.td.data['regions'] = "Balkan, Southern Europe, Europe"
        self.td.data['emd'] = "Refer Documents"
        self.td.data['funding_agency'] = "Self-Funded"
        # self.td.data['address'] = "Albania"
        self.td.data['fax_number']="Refer Document"
        self.td.data['published_date'] = datetime.now().strftime('%Y/%m/%d')
        # self.td.data['telephone']="Refer Document"
        # self.td.data['email']="Refer Document"
        # self.td.data['contact_person']="Refer Document"
        self.td.data['cpv_codes']=""


    def clean_data(self):
        try:
            self.td.cleanup(filler='', translate_fields=['tender_title', 'description','authority_name','address','contact_person'])  # 'tender_title','description'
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

    def search_setup(self):
        retries = 5
        while retries > 0:
            try:

                start_date_element = WebDriverWait(self.driver, 10).until(
                    EC.visibility_of_element_located((By.ID, "datepicker1_from"))
                )
                self.driver.execute_script("arguments[0].removeAttribute('readonly');", start_date_element)
                self.driver.execute_script("arguments[0].removeAttribute('disabled');", start_date_element)
                self.published_from_date = self.convert_date_format(self.published_from_date)
                if self.published_from_date:
                    start_date_element.clear()
                    start_date_element.send_keys(self.published_from_date)
                    logger.log(f"Set 'Published From' date to {self.published_from_date}.", category="INFO")

                end_date_element = WebDriverWait(self.driver, 10).until(
                    EC.visibility_of_element_located((By.ID, "datepicker1_to"))
                )
                self.driver.execute_script("arguments[0].removeAttribute('readonly');", end_date_element)
                self.driver.execute_script("arguments[0].removeAttribute('disabled');", end_date_element)
                self.published_to_date = self.convert_date_format(self.published_to_date)
                if self.published_to_date:
                    end_date_element.clear()
                    end_date_element.send_keys(self.published_to_date)
                    logger.log(f"Set 'Published To' date to {self.published_to_date}.", category="INFO")
                    time.sleep(5)

                search_button = WebDriverWait(self.driver, timeout=30).until(
                    EC.presence_of_element_located((By.ID, "submit_btn"))
                )
                self.driver.execute_script("arguments[0].click();", search_button)
                logger.log("Clicked search button using JavaScript.", category="INFO")
                logger.log("Successfully set search criteria")
                time.sleep(3)
                return True

            except TimeoutException as e:
                logger.log("Timeout during search setup. Retrying after page refresh...", category='WARNING',
                           exception=e)
                retries -= 1
                self.driver.refresh()
                time.sleep(10)

        logger.log("Max retries exceeded. Search setup failed.", category="CRITICAL")
        return False

    def convert_date_format(self, date_str):
        try:
            return datetime.strptime(date_str, "%d-%m-%Y").strftime("%Y-%m-%d")
        except ValueError:
            try:
                return datetime.strptime(date_str, "%Y-%m-%d").strftime("%Y-%m-%d")
            except ValueError as e:
                logger.log(f"Error parsing date: {date_str}. Exception: {e}", category="ERROR")
                raise


class CA_Scraper:
    def __init__(self):
        self.total_scraped = 0
        self.pages_parsed = 0
        self.logger = logger
        self.published_from_date = (datetime.now() - timedelta(days=START_DAYS_AGO)).strftime('%Y-%m-%d')
        self.published_to_date = (datetime.now() - timedelta(days=END_DAYS_AGO)).strftime('%Y-%m-%d')

        # Ignoring all warnings from modules
        warnings.filterwarnings("ignore", category=FutureWarning)

        # Suppress all logs below ERROR level
        logging.basicConfig(level=logging.ERROR)


        self.json_saver = output_json.DataSaver(SCRIPT_NAME, fields=config.CA_FIELDS)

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
                    return
                fn.load_page(self.driver, url=URL)
                self.logger.log(message=f"Webpage loaded successfully.",
                                category='INFO')
            except Exception as e:
                scrape_retries -= 1
                self.logger.log(message="Page could not be loaded. TERMINATING SCRIPT.",
                                category='CRITICAL', exception=e)

            time.sleep(5)
            self.select_page_count()
            # Going to start page
            for i in range(start_page - 1):
                self.goto_next_page()

            self.parse_table()
        except Exception as e:
            self.logger.log(message=f"Exception while running script or No data found ", exception=e)
            scrape_retries -= 1

        self.driver.quit()

        if not scrape_complete and scrape_retries >= 0:
            self.main(self.pages_parsed + 1)

    def select_page_count(self):
        retries = 5
        while retries > 0:
            try:

                start_date_element = WebDriverWait(self.driver, 10).until(
                    EC.visibility_of_element_located((By.ID, "datepicker1_from"))
                )
                self.driver.execute_script("arguments[0].removeAttribute('readonly');", start_date_element)
                self.driver.execute_script("arguments[0].removeAttribute('disabled');", start_date_element)
                self.published_from_date = self.convert_date_format(self.published_from_date)
                if self.published_from_date:
                    start_date_element.clear()
                    start_date_element.send_keys(self.published_from_date)
                    logger.log(f"Set 'Published From' date to {self.published_from_date}.", category="INFO")

                end_date_element = WebDriverWait(self.driver, 10).until(
                    EC.visibility_of_element_located((By.ID, "datepicker1_to"))
                )
                self.driver.execute_script("arguments[0].removeAttribute('readonly');", end_date_element)
                self.driver.execute_script("arguments[0].removeAttribute('disabled');", end_date_element)
                self.published_to_date = self.convert_date_format(self.published_to_date)
                if self.published_to_date:
                    end_date_element.clear()
                    end_date_element.send_keys(self.published_to_date)
                    logger.log(f"Set 'Published To' date to {self.published_to_date}.", category="INFO")
                    time.sleep(5)

                search_button = WebDriverWait(self.driver, timeout=30).until(
                    EC.presence_of_element_located((By.ID, "submit_btn"))
                )
                self.driver.execute_script("arguments[0].click();", search_button)
                logger.log("Clicked search button using JavaScript.", category="INFO")
                logger.log("Successfully set search criteria")
                time.sleep(3)
                return True

            except TimeoutException as e:
                logger.log("Timeout during search setup. Retrying after page refresh...", category='WARNING',
                           exception=e)
                retries -= 1
                self.driver.refresh()
                time.sleep(10)

        logger.log("Max retries exceeded. Search setup failed.", category="CRITICAL")
        return False
    def goto_next_page(self):
        global scraped_pages
        try:
            next_page_button = WebDriverWait(self.driver, timeout=5).until(
                EC.presence_of_element_located((By.XPATH, "//li/a[text()='next >']"))
            )
            self.driver.execute_script("arguments[0].click();", next_page_button)
            scraped_pages += 200
            self.pages_parsed += 1
            return True
        except:
            return False

    def parse_table(self):
        global scrape_retries, scrape_complete, golbal_break
        MAX_RETRIES = 2
        row_index = 0
        retries = MAX_RETRIES
        time.sleep(3)
        table_rows = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_all_elements_located((By.XPATH, "//table[@id='results_table']/tbody/tr"))
        )

        while row_index < len(table_rows):
            if golbal_break:
                self.logger.log(message='Fetched Data within the Published Date', category='INFO')
                return

            try:
                # Initializing contract award object
                self.ca = bigclass.ContractAwards(WEB_URL_NAME)
                self.set_static_values()


                tender_url = WebDriverWait(table_rows[row_index], timeout=10).until(
                    EC.presence_of_element_located((By.XPATH, "./td[2]//a"))
                ).get_attribute('href')
                self.ca.data['documents']=tender_url

                # Go to the tender details page
                details_page = self.tander_details_page(url=tender_url)
                table = WebDriverWait(self.driver, timeout=30).until(
                    EC.presence_of_element_located((By.XPATH, ".//table[@class='table']"))
                )


                '''change the below code to based on main page and the details page data available'''

                try:
                    self.ca.data['tender_notice_no'] = self.ca.data['uid'] = self.driver.find_element(By.XPATH,
                                                                                                      ".//tr[4]//td[2]").text.strip()
                    self.logger.log(message='Successfully scraped tender_notice_no field.', category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping tender_notice_no field.', category='ERROR', exception=e)

                try:
                    self.ca.data['org_name'] = table.find_element(By.XPATH, ".//tr[2]//td[2]").text.strip()
                    self.logger.log(message='Successfully scraped authority_name field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping authority_name field.',
                                    category='ERROR', exception=e)

                try:
                    self.ca.data['title'] =  self.ca.data['description'] =self.driver.find_element(By.XPATH,".//tr[3]//td[2]").text.strip()
                    self.logger.log(message='Successfully scraped title field.', category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping title field.', category='ERROR', exception=e)

                try:
                    self.ca.data['contractor_details']  =self.driver.find_element(By.XPATH,".//tr[14]//td[2]").text.strip()
                    self.logger.log(message='Successfully scraped contractor_details field.', category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping contractor_details field.', category='ERROR', exception=e)

                try:
                    original_award_date = table.find_element(By.XPATH,
                                                                                 ".//tr[16]//td[2]").text.strip()
                    self.ca.data['original_awards_publish_date']=original_award_date
                    self.logger.log('Successfully scraped original_awards_publish_date field.',)
                except Exception as e:
                    self.logger.log(message='Error scraping original_awards_publish_date field.',
                                    category='ERROR', exception=e)

                self.extract_data_from_pdf()
                # Cleaning and Storing Data
                self.clean_data()
                self.json_saver.update(self.ca.data)
                self.logger.log(message=f'Document data added to csv.{self.ca.data}', category='INFO')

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

        # Moving to the next page after the page has been parsed
        self.pages_parsed += 1
        self.logger.log(message=f"Pages parsed: {self.pages_parsed}", category='INFO')
        if self.goto_next_page():
            self.parse_table()
            scrape_retries = 1
        else:
            scrape_complete = True

    def extract_data_from_pdf(self):
        try:
            link = WebDriverWait(self.driver, 30).until(
                EC.element_to_be_clickable((By.XPATH, "//a[contains(text(), 'Announcement of Procurement')]"))
            )
            href_url = link.get_attribute('href')
            self.driver.execute_script("window.open(arguments[0], '_blank');", href_url)
            logger.log("Opened 'Documents' link in a new tab.", category="INFO")

            self.goto_tab(-1)
            logger.log("Switched to the new tab.", category="INFO")
            time.sleep(5)

            response = requests.get(href_url)

            if response.status_code == 200:
                with open("temp_pdf.pdf", "wb") as pdf_file:
                    pdf_file.write(response.content)

                reader = PdfReader("temp_pdf.pdf")
                text = ""
                for page in reader.pages:
                    text += page.extract_text()

                tel_match = re.search(
                    r"(Tel/Fax|Tel/Faks|Tel)\s*[:\-]?\s*(\+?\d{1,3}[\s\-]?\(?\d{2,4}\)?[\s\-]?\d{2,4}[\s\-]?\d{2,4})",
                    text)
                email_match = re.search(r"(E-mail)\s*[:\-]?\s*([A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,6})", text)

                tel_match1 = re.search(
                    r"(Tel/Fax|Tel/Faks|Tel)\s*(\+?\d{1,3}[\s\-]?\(?\d{2,4}\)?[\s\-]?\d{2,4}[\s\-]?\d{2,4})", text)
                email_match2 = re.search(r"E-mail\s*([A-Za-z0-9._%+-]+@[A-ZaZ0-9.-]+\.[A-Za-z]{2,6})", text)

                #  telephone and email
                if tel_match or tel_match1:
                    self.ca.data['telephone_no'] = tel_match.group(2) if tel_match else tel_match1.group(2)
                    logger.log(f"Tel/Fax: {self.ca.data['telephone_no']}")
                else:
                    self.ca.data['telephone_no'] = "Refer document"
                    logger.log("Couldn't find Tel/Fax.")

                if email_match or email_match2:
                    self.ca.data['email'] = email_match.group(2) if email_match else email_match2.group(1)
                    logger.log(f"E-mail: {self.ca.data['email']}")
                else:
                    self.ca.data['email'] = "Refer document"
                    logger.log("Couldn't find E-mail.")

                # Extract address
                address_match = re.search(
                    r"Adresa\s*[:\-]?\s*(.*?)(?=\s*(Tel|e-mail|web|Fax|Faks|Phone|Email|Website))", text)

                if address_match:
                    self.ca.data['org_address'] = address_match.group(1).strip() + ", Albania"
                    logger.log(f"Address: {self.ca.data['org_address']}")
                else:
                    self.ca.data['org_address'] = "Refer document"
                    logger.log("Couldn't find address in the PDF.")

                # Extract contact person
                person_match = re.search(
                    r"Personi\s*Përgjegjës\s*[:\-]?\s*([A-Za-z\s]+)", text)

                if person_match:
                    self.ca.data['contact_person'] = person_match.group(1).strip()
                    logger.log(f"Personi Përgjegjës: {self.ca.data['contact_person']}")
                else:
                    self.ca.data['contact_person'] = "Refer document"
                    logger.log("Couldn't find Personi Përgjegjës in the PDF.")

            self.clear_extra_tabs()
            logger.log("Closed the new tab and cleared any extra tabs.", category="INFO")

        except Exception as e:
            logger.log(f"Error extracting data from PDF: {e}")
        finally:
            logger.log("Extraction process completed.")

    def parse_date(self, row=None):
        global date_matched_retry, golbal_break
        try:
            published_date = WebDriverWait(row, timeout=5).until(
                EC.presence_of_element_located((By.XPATH, "./td[3]"))
            ).text.replace('Amended', '').strip()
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
                    message=f"Published Date '{published_date}' is not within the given threshold")  # , out of date matched count is: {date_matched_retry}")
                date_matched_retry -= 1
                if date_matched_retry <= 0:
                    golbal_break = True

                return False

            self.ca.data['original_awards_publish_date'] = published_date
            self.logger.log(message='Successfully scraped published_date field.',
                            category='DEBUG')
            return True
        except:
            self.logger.log(message='Could not scrape original_published_date field.',
                            category='WARNING')
            return False


    def tander_details_page(self, row=None, url=None, retries=2):
        try:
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

        self.ca.data['project_location'] = 'Albania'
        self.ca.data['regions'] = 'Balkan, Southern Europe, Europe'
        self.ca.data['funding_agency'] = 'Self-Funded'
        # self.ca.data['org_address']='Albania'
        self.ca.data['awards_published_date'] = datetime.now().strftime('%Y-%m-%d')
        self.ca.data['fax_number']='Refer Document'
        self.ca.data['cpv_codes']=""


    def clean_data(self):
        try:
            self.ca.cleanup(filler='', translate_fields=['title', 'description','org_name','contractor_details','org_address'])  # 'title','description'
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

    def convert_date_format(self, date_str):
        """Convert date string to 'YYYY-MM-DD' format."""
        try:
            return datetime.strptime(date_str, "%d-%m-%Y").strftime("%Y-%m-%d")
        except ValueError:
            try:
                return datetime.strptime(date_str, "%Y-%m-%d").strftime("%Y-%m-%d")

            except ValueError as e:
                try:
                    return datetime.strptime(date_str, "%d.%m.%Y").strftime("%Y-%m-%d")
                except ValueError as e:
                    logger.log(f"Error parsing date: {date_str}. Exception: {e}", category="ERROR")
                    raise



    def scrape_all_hrefs(self):

        try:
            table = WebDriverWait(self.driver, timeout=30).until(
                EC.presence_of_element_located((By.XPATH, ".//table[@class='table']"))
            )

            links = table.find_elements(By.XPATH, ".//a[@class='links']")

            hrefs = []
            for link in links:
                href = link.get_attribute('href')
                if href:
                    hrefs.append(href)

            logger.log(f"Scraped links: {hrefs}", category="INFO")
            return hrefs

        except Exception as e:
            logger.log(f"Error scraping links: {e}", category='ERROR', exception=e)


if __name__ == '__main__':
    try:
        Scraper()
        SCRIPT_NAME = "CA_" + WEB_URL_NAME
        URL = "https://openprocurement.al/en/tender/list/status_id/2"
        CA_Scraper()
    except Exception as e:
        logger.log(message="Error while running script.",
                   category='ERROR', exception=e)

