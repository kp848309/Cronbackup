import os
import sys
import time
import warnings
import logging
import re

import requests
from PyPDF2 import PdfReader
from deep_translator import GoogleTranslator
from selenium.common import TimeoutException, NoSuchWindowException, NoSuchElementException
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from datetime import date, datetime, timedelta
from dateutil.relativedelta import relativedelta
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from bidsinfoglobal import functions as fn, output_json, logs, config, bigclass

URL = "https://www.contratosdegalicia.gal/portada.jsp"
WEB_URL_NAME = "contratosdegalicia.gal"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = "%d/%m/%Y"
START_DAYS_AGO = 1
END_DAYS_AGO = 0
START_PAGE = 1

scrape_complete = False
scraped_pages = 0
scrape_retries = 1
date_matched_retry = 100
golbal_break = False

logger = logs.Logging(SCRIPT_NAME)

class Scraper:
    def __init__(self):
        self.total_scraped = 0
        self.pages_parsed = 0
        date_matched_retry = 100

        self.logger = logger
        self.published_from_date = (datetime.now() - timedelta(days=START_DAYS_AGO)).strftime('%Y-%m-%d')
        self.published_to_date = (datetime.now() - timedelta(days=END_DAYS_AGO)).strftime('%Y-%m-%d')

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
            # if self.driver is None:
            #     self.driver = self.setup_driver()

            try:
                self.driver = fn.init_chrome_driver(options_list=['--headless',
                                                                  "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/87.0.4280.88 Safari/537.36"])  # '--headless','--ignore-certificate-errors','--allow-running-insecure-content','--disable-web-security','--log-level=3' ## when script final make it headless
                self.driver.maximize_window()
                self.logger.log(message=f"Initialized chromedriver.",
                                category='INFO')
                self.driver.maximize_window()
                self.logger.log(message=f"Initialized chromedriver with translation enabled.",
                                category='INFO')
            except Exception as e:
                scrape_retries -= 1
                self.logger.log(message="Chromedriver could not be initialized. TERMINATING SCRIPT.",
                                category='CRITICAL', exception=e)

            try:
                if golbal_break == True:
                    self.logger.log(message='Fetched Data within the Published Date',
                                    category='INFO')
                    self.driver.quit()
                    return
                fn.load_page(self.driver, url=URL)
                self.logger.log(message=f"Webpage loaded successfully.",
                                category='INFO')
            except Exception as e:
                scrape_retries -= 1
                self.logger.log(message="Page could not be loaded. TERMINATING SCRIPT.",
                                category='WARNING', exception=e)

            self.search_setup()
            time.sleep(5)
            for i in range(start_page - 1):
                self.goto_next_page()

            self.parse_table()
        except Exception as e:
            self.logger.log(message=f"Exception while running script.",
                            category='ERROR', exception=e)
            scrape_retries -= 1

        if self.driver:
            self.driver.quit()

        if not scrape_complete and scrape_retries >= 0:
            self.main(self.pages_parsed)


    def goto_next_page(self):
        global scraped_pages
        try:
            next_page_button = WebDriverWait(self.driver, timeout=5).until(
                EC.presence_of_element_located((By.XPATH, "//div[@class='table-responsive']//div[@id='tabResultados_wrapper']//div[@class='row']//div[@class='col-sm-7']//div[@id='tabResultados_paginate']//ul[@class='pagination']//li[@id='tabResultados_next']"))
            )
            self.driver.execute_script("arguments[0].click();", next_page_button)
            logger.log("Navigate to next page")
            scraped_pages += 200
            self.pages_parsed += 1
            return True
        except:
            return False

    def search_setup(self):
        retries = 1
        while retries > 0:
            try:
                advanced_search_link = WebDriverWait(self.driver, 20).until(
                    EC.element_to_be_clickable(
                        (By.XPATH, "//div[@class='row']//div[@class='col-sm-12']//div[@id='accordionL']//div[4][@class='panel panel-pcpg']//a//span//em[@class='glyphicon glyphicon-plus']"))
                )
                advanced_search_link.click()
                checkbox = WebDriverWait(self.driver, 10).until(
                    EC.element_to_be_clickable(
                        (By.XPATH,
                         "//div[@id='collapse4L']//div[@class='panel-body']//div[@class='card-body']//div[@class='col-sm-6 col-xs-12']"))
                )
                e1_checkbox = checkbox.find_element(By.ID,"e1")
                if not e1_checkbox.is_selected():
                    e1_checkbox.click()
                    self.logger.log("Selected ' In the deadline for submission of offers' checkbox.", category='INFO')
                    time.sleep(1)
                logger.log("Clicked on checkbox ", category="INFO")
                time.sleep(5)

                search_button = WebDriverWait(self.driver, 20).until(
                    EC.element_to_be_clickable((By.XPATH ,"//div[@class='col-lg-12 col-md-12 col-sm-12 col-xs-12 text-right']//button[@id='cmdBuscarLic']"))
                )
                search_button.click()
                logger.log("Clicked search button using JavaScript.", category="INFO")
                logger.log("Successfully set search criteria")
                time.sleep(5)
                return True

            except TimeoutException as e:
                logger.log("Timeout during search setup. Retrying after page refresh...", category='WARNING',
                           exception=e)
                retries -= 1
                self.driver.refresh()
                time.sleep(10)

        logger.log("Max retries exceeded. Search setup failed.", category="CRITICAL")
        return False

    def parse_table(self):
        global scrape_retries, scrape_complete, golbal_break,date_matched_retry
        MAX_RETRIES = 2
        row_index = 0
        retries = MAX_RETRIES
        time.sleep(3)
        table_rows = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_all_elements_located((By.XPATH, "//table[@id='tabResultados']/tbody/tr"))
        )
        logger.log("Found table")
        # allData_link = WebDriverWait(self.driver, 20).until(
        #     EC.element_to_be_clickable(
        #         (By.XPATH,
        #          "//div[@class='row']//div[@class='col-sm-3 col-xs-12']//div[@id='tabResultados_length']"))
        # )
        # logger.log("Found all data")
        # dropdown = allData_link.find_element(By.XPATH, "//select[@name='tabResultados_length']")
        # logger.log("Found dropdown")
        # select = Select(dropdown)
        #
        # select.select_by_value("-1")
        #
        # selected_option = select.first_selected_option
        # print(f"Selected option: {selected_option.text}")
        time.sleep(10)

        while row_index < len(table_rows):
            if golbal_break:
                self.logger.log(message='Fetched Data within the Published Date', category='INFO')
                golbal_break = False
                return

            try:
                self.td = bigclass.Tenders(WEB_URL_NAME)
                self.set_static_values()
                try:
                    published_date = table_rows[row_index].find_element(By.XPATH, "./td[2]").text.strip()

                    published_date_obj = datetime.strptime(published_date, "%d-%m-%Y")

                    published_from_date_obj = datetime.strptime(self.published_from_date, "%Y-%m-%d")
                    published_to_date_obj = datetime.strptime(self.published_to_date, "%Y-%m-%d")

                    if not (published_from_date_obj <= published_date_obj <= published_to_date_obj):
                        logger.log(
                            f"Skipping row {row_index} as the published date {published_date} is out of the desired range.",
                            category="INFO")

                        date_matched_retry -= 1
                        self.logger.log(
                            message=f"Published Date '{published_date}' is not within the given threshold, ",category="INFO")
                        print(f"Date matched retry after decrementing: {date_matched_retry}")

                        if date_matched_retry <= 0:
                            golbal_break = True
                            self.logger.log(
                                message="Date matched retry counter reached 0. Stopping execution.", category="INFO")
                            return

                        row_index += 1
                        continue
                    try:
                        date_str = table_rows[row_index].find_element(By.XPATH, "./td[2]").text.strip()

                        original_published_date = datetime.strptime(date_str, "%d-%m-%Y").strftime("%Y-%m-%d")

                        self.td.data['original_published_date'] = original_published_date

                        self.logger.log(message='Successfully scraped and formatted original_published_date field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping or formatting original_published_date field.',
                                        category='ERROR', exception=e)
                        self.td.data['original_published_date'] = "Refer Document"

                    # estimated_cost
                    try:
                        self.td.data['estimated_cost'] = table_rows[row_index].find_element(By.XPATH,
                                                                                            "./td[4]").text.strip()
                        self.logger.log(message='Successfully scraped estimated_cost field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping estimated_cost field.',
                                        category='ERROR', exception=e)
                        self.td.data['estimated_cost'] = "Refer Document"

                        # authority name
                    try:
                        self.td.data['authority_name'] = table_rows[row_index].find_element(By.XPATH,
                                                                                            "./td[6]//a").text.strip()
                        self.logger.log(message='Successfully scraped authority_name field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping authority_name field.',
                                        category='ERROR', exception=e)

                        # title
                    try:
                        title = table_rows[row_index].find_element(By.XPATH, "./td[3]//a")

                        title_element = self.driver.execute_script("return arguments[0].textContent;", title).strip()

                        logger.log(f"title : {title_element}")
                        self.td.data['tender_title']=self.td.data['description']= title_element
                        self.td.data['description'] = title_element
                        self.logger.log(message='Successfully scraped tender_title field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping tender_title field.',
                                        category='ERROR', exception=e)
                        self.td.data['description'] = self.td.data['tender_title'] = "Refer Document"

                        # Address
                    org_url = WebDriverWait(table_rows[row_index], timeout=10).until(
                        EC.presence_of_element_located((By.XPATH, "./td[6]//a"))
                    ).get_attribute('href')
                    logger.log("found Tender url")
                    self.driver.execute_script(f"window.open('{org_url}', '_blank');")
                    self.goto_tab(1)
                    logger.log("Click on org name")
                    time.sleep(5)
                    general_details = WebDriverWait(self.driver, timeout=10).until(
                        EC.presence_of_element_located((By.XPATH,
                                                        "//section[@id='consulta']//div[@class='container-fluid']//div[@id='organismo']//ul[@class='nav nav-tabs']//li[@id='infoXeral']//a"))
                    )
                    self.driver.execute_script("arguments[0].click();", general_details)
                    logger.log("Found general details")
                    time.sleep(2)
                    try:
                        address_link = WebDriverWait(self.driver, 20).until(
                            EC.element_to_be_clickable(
                                (By.XPATH,
                                 "//div[@class='tab-content']//div[@id='consulta-infoxeral']//section[@class='info']//div[@id='accordionOrg']//div[@class='panel panel-pcpg']//div[@class='panel-heading']//div[@class='panel-title pcpg-fg-color']//a[contains(text(),'Enderezo')]"))
                        )
                        assert address_link.text.strip() == 'Enderezo', f"Expected 'Enderezo', but got {address_link.text.strip()}"

                        self.driver.execute_script("arguments[0].click();", address_link)
                        logger.log("click on address field")
                        import re

                        address_data1 = WebDriverWait(self.driver, 20).until(
                            EC.element_to_be_clickable(
                                (By.XPATH,
                                 "//div[@class='tab-content']//div[@id='consulta-infoxeral']//section[@class='info']//div[@id='accordionOrg']//div[@class='panel panel-pcpg']//div[@id='collapse1Org']//div[@class='panel-body']//div[@class='container-fluid']//div[@class='row']//div[1][@class='col-sm-12']//span"))
                        )
                        address_element1 = self.driver.execute_script("return arguments[0].textContent;",
                                                                      address_data1).strip()
                        logger.log(address_element1)
                        address_data2 = WebDriverWait(self.driver, 20).until(
                            EC.element_to_be_clickable(
                                (By.XPATH,
                                 "//div[@class='tab-content']//div[@id='consulta-infoxeral']//section[@class='info']//div[@id='accordionOrg']//div[@class='panel panel-pcpg']//div[@id='collapse1Org']//div[@class='panel-body']//div[@class='container-fluid']//div[@class='row']//div[2][@class='col-sm-12']//span"))
                        )
                        address_element2 = self.driver.execute_script("return arguments[0].textContent;",
                                                                      address_data2).strip()
                        logger.log(address_element2)

                        address = address_element1 + " " + address_element2

                        cleaned_address = re.sub(r'\s+', ' ',address)
                        cleaned_address = cleaned_address.strip()
                        cleaned_address = re.sub(r'\s-\s', ' - ', cleaned_address)

                        self.td.data['address'] = cleaned_address
                        logger.log(self.td.data['address'])

                        time.sleep(2)

                    except:
                        logger.log("Not found")
                        self.td.data['address'] = "Refer Document"

                    self.clear_extra_tabs()

                except Exception as e:
                    self.logger.log(message=f"Error scraping data for row {row_index}.", exception=e)
                    retries -= 1
                    row_index += 1
                    time.sleep(3)
                    continue


                tender_url = WebDriverWait(table_rows[row_index], timeout=10).until(
                    EC.presence_of_element_located((By.XPATH, "./td[3]//a"))
                ).get_attribute('href')
                logger.log("found Tender url")
                self.td.data['documents']=tender_url

                # Go to the tender details page
                details_page = self.tander_details_page(url=tender_url)
                div = WebDriverWait(self.driver, timeout=20).until(
                    EC.presence_of_element_located((By.XPATH, "//section[@id='consulta']//div[@id='consulta-datos-xerais']//div[@class='container-fluid']//div[@class='box-pcpg']"))
                )
                logger.log("Found div")

                '''change the below code to based on main page and the details page data available'''
                #Tender no
                try:
                    ref_no = WebDriverWait(self.driver, timeout=10).until(
                        EC.presence_of_element_located((By.XPATH,
                                                        "//section[@id='consulta']//div[@id='consulta-datos-xerais']//div[@class='container-fluid']//div[@class='box-pcpg']//div[@class='col-md-12 col-sm-12 ']//div//div[@class='infoReferencia']//dl//dd"))
                    )
                    ref_no_element = self.driver.execute_script("return arguments[0].textContent;",ref_no).strip()

                    logger.log(f"Reference Number: {ref_no_element}")
                    self.td.data['tender_no'] = self.td.data['uid']=ref_no_element
                    self.logger.log(f'Successfully scraped tender_no field.{self.td.data["tender_no"]}')
                except Exception as e:
                    self.logger.log("Tender no not found")
                    self.td.data['uid'] = self.td.data['tender_no']="Refer Document"

                #closing_date
                dateandtime = WebDriverWait(self.driver, timeout=10).until(
                    EC.presence_of_element_located((By.XPATH,
                                                    "//div[@class='container-fluid']//div[@id='consultaTabs']//div[@class='tab-content']//div[@id='consulta-datos']//section[@id='panel-info']//div[4][@class='panel panel-pcpg']//div[@class='panel-body']//div[@class='panel panel-consulta']//div[@class='panel-body']//dl[1]//dd"))
                )
                logger.log("Found div")
                date_element = self.driver.execute_script("return arguments[0].textContent;", dateandtime).strip()

                logger.log(date_element)
                date_formats = [
                    "%m/%d/%Y %I:%M:%S %p",
                    "%d/%m/%Y %I:%M:%S %p",
                    "%m/%d/%Y %I:%M %p",
                    "%d/%m/%Y %I:%M %p",
                    "%m/%d/%Y %H:%M:%S",
                    "%d/%m/%Y %H:%M:%S",
                    "%m/%d/%Y %H:%M",
                    "%d/%m/%Y %H:%M",

                ]
                try:
                    dateandtime = WebDriverWait(self.driver, timeout=10).until(
                        EC.presence_of_element_located((By.XPATH,
                                                        "//div[@class='container-fluid']//div[@id='consultaTabs']//div[@class='tab-content']//div[@id='consulta-datos']//section[@id='panel-info']//div[4][@class='panel panel-pcpg']//div[@class='panel-body']//div[@class='panel panel-consulta']//div[@class='panel-body']//dl[@class='dl-horizontal']//dt[contains(text(), 'Data e hora:')]//following-sibling::dd"))
                    )
                    logger.log("Found div")
                    date_str = self.driver.execute_script("return arguments[0].textContent;", dateandtime).strip()
                    date_obj = None
                    for fmt in date_formats:
                        try:
                            date_obj = datetime.strptime(date_str, fmt)
                            break
                        except ValueError:
                            continue

                    if date_obj is None:
                        raise ValueError(f"Date format not recognized: {date_str}")

                    self.td.data['closing_date'] = date_obj.strftime("%Y/%m/%d")

                    self.logger.log(
                        message=f'Successfully scraped closing_date field: {self.td.data["closing_date"]}',
                        category='DEBUG'
                    )

                except Exception as e:
                    self.td.data['closing_date'] = fn.date_after_n_months(6, fn.get_dwt())
                    self.logger.log(message='Error scraping or converting closing_date field. Using fallback.',
                                    category='ERROR', exception=e)

                # Cleaning and Storing Data
                self.clean_data()
                self.json_saver.update(self.td.data)
                self.logger.log(message=f'Document data added to csv.{self.td.data}', category='INFO')

                self.total_scraped += 1
                self.logger.log(
                    message=f"Documents scraped in this session: {self.total_scraped}",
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
                        exception=e)

                    retries -= 1
                    row_index += 1
                    time.sleep(3)

        self.pages_parsed += 1
        self.logger.log(message=f"Pages parsed", category='INFO')

        if self.goto_next_page():
            self.parse_table()
            scrape_retries = 1
        else:
            scrape_complete = True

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

    def set_static_values(self):
        self.td.data['tender_type'] = "Live"
        self.td.data['tender_competition'] = "Not-Specified"
        self.td.data['country'] = "Spain"
        self.td.data['regions'] = "Southern Europe, Europe"
        self.td.data['emd'] = "Refer Documents"
        self.td.data['funding_agency'] = "Self-Funded"
        self.td.data['email']="Refer Document"
        self.td.data['fax_number']="Refer Document"
        self.td.data['telephone']="Refer Document"
        self.td.data['contact_person']="Refer Document"
        self.td.data['published_date'] = datetime.now().strftime('%Y/%m/%d')

    def clean_data(self):
        try:
            self.td.cleanup(filler='', translate_fields=['tender_title', 'description','authority_name','contact_person','tender_no','address','uid'])  # 'tender_title','description'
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
        try:
            return datetime.strptime(date_str, "%d/%m/%Y").strftime("%d/%m/%Y")
        except ValueError:
            logger.log(f"First format failed. Trying '%d/%m/%Y' with input: {date_str}", category="DEBUG")
            try:
                return datetime.strptime(date_str, "%Y-%m-%d").strftime("%d/%m/%Y")
            except ValueError as e:

                logger.log(f"Error parsing date: {date_str}. Exception: {e}", category="ERROR")
                raise



if __name__ == '__main__':
    Scraper()

