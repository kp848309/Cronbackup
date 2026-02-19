import os
import sys
import time
import warnings
import logging
import re
from deep_translator import GoogleTranslator
from selenium.common import TimeoutException, NoSuchWindowException, NoSuchElementException
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from datetime import date, datetime, timedelta
from dateutil.relativedelta import relativedelta
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from bidsinfoglobal import functions as fn, output_json, logs, config, bigclass

URL = "https://riigihanked.riik.ee/rhr-web/#/search"
WEB_URL_NAME = "rigihanked.riik.ee"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = "%d/%m/%Y"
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
        self.published_from_date = (datetime.now() - timedelta(days=START_DAYS_AGO)).strftime('%d.%m.%Y')
        self.published_to_date = (datetime.now() - timedelta(days=END_DAYS_AGO)).strftime('%d.%m.%Y')
        logger.log(self.published_from_date)
        logger.log(self.published_to_date)

        warnings.filterwarnings("ignore", category=FutureWarning)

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
            english_button = WebDriverWait(self.driver, 30).until(
                EC.element_to_be_clickable((By.XPATH, "//li/a[contains(text(), 'In English')]"))
            )
            english_button.click()
            logger.log("Clicked on 'In English' button", category="INFO")
            time.sleep(5)

            self.search_and_scrape()
            time.sleep(2)

        except Exception as e:
            self.logger.log(message=f"Exception while running script.",
                            category='ERROR', exception=e)
            scrape_retries -= 1

        self.driver.quit()

        if not scrape_complete and scrape_retries >= 0:
            self.main(self.pages_parsed + 1)

    def search_and_scrape(self):
        search_criteria = ["string:11", "string:04", "string:14", "string:02"]

        for state_value in search_criteria:
            self.apply_search_criteria(state_value)
            self.parse_table()
            self.click_back_to_search()


    def click_back_to_search(self):
        try:
            back_to_search_link = WebDriverWait(self.driver, 30).until(
                EC.element_to_be_clickable((By.XPATH, "//a[@ng-click='$ctrl.backToLinks()']"))
            )
            back_to_search_link.click()
            logger.log("Clicked 'Back to search' link", category="INFO")
            time.sleep(5)
        except TimeoutException as e:
            logger.log("Timeout while trying to click 'Back to search' link.", category='ERROR', exception=e)
        except Exception as e:
            logger.log("An error occurred while clicking 'Back to search' link.", category='ERROR', exception=e)

    def apply_search_criteria(self, state_value):
        retries = 5
        while retries > 0:
            try:
                time.sleep(3)

                procurement_date = WebDriverWait(self.driver, 20).until(
                    EC.visibility_of_element_located((By.ID, "procurement-process-reveal-date"))
                )
                clear_button = WebDriverWait(self.driver, 20).until(
                    EC.element_to_be_clickable((By.XPATH, "//button[@class='btn btn-link btn-clear ng-scope']"))
                )
                clear_button.click()
                logger.log("Clicked on 'Clear' button to remove existing date.", category="INFO")

                procurement_date.click()
                logger.log("Clicked on 'procurement input box' button.", category="INFO")

                logger.log(f"Published From Date: {self.published_from_date}", category="INFO")
                logger.log(f"Published To Date: {self.published_to_date}", category="INFO")

                # Set the 'Published From' date
                self.driver.execute_script("""
                                                   var startDateInput = document.getElementById('procurement-process-reveal-date-start');
                                                   var angularScope = angular.element(startDateInput).scope();
                                                   angularScope.$ctrl.editableDate = arguments[0];
                                                   angularScope.$apply();  
                                               """, self.published_from_date)
                logger.log(f"Set 'Published From' date to {self.published_from_date}.", category='INFO')

                # Set the 'Published To' date
                self.driver.execute_script("""
                                                   var endDateInput = document.getElementById('procurement-process-reveal-date-end');
                                                   var angularScope = angular.element(endDateInput).scope();
                                                   angularScope.$ctrl.editableDate = arguments[0];
                                                   angularScope.$apply();  
                                               """, self.published_to_date)
                logger.log(f"Set 'Published To' date to {self.published_to_date}.", category='INFO')

                state_select = WebDriverWait(self.driver, 20).until(
                    EC.presence_of_element_located((By.ID, "state-code"))
                )
                select = Select(state_select)
                select.select_by_value(state_value)
                logger.log(f"Selected state with value: {state_value}", category="INFO")
                time.sleep(10)

                # Click the 'Search' button
                search_button = WebDriverWait(self.driver, 20).until(
                    EC.element_to_be_clickable(
                        (By.CSS_SELECTOR, "button.btn-primary[ng-click='$ctrl.doClickAction()']"))
                )
                search_button.click()
                logger.log("Clicked 'Search procurement' button.", category="INFO")
                logger.log("Successfully set search criteria.")
                time.sleep(3)

                return True

            except TimeoutException as e:
                logger.log("Timeout during search setup. Retrying after page refresh...", category='WARNING',
                           exception=e)
                retries -= 1
                self.driver.refresh()
                time.sleep(10)
            except Exception as e:
                logger.log("An error occurred during search setup. Retrying...", category='WARNING', exception=e)
                retries -= 1
                self.driver.refresh()
                time.sleep(10)

        logger.log("Max retries exceeded. Search setup failed.", category="CRITICAL")
        return False

    def parse_table(self):
        global scrape_retries, scrape_complete, golbal_break
        MAX_RETRIES = 2
        row_index = 0
        retries = MAX_RETRIES
        time.sleep(3)
        self.scroll_until_all_loaded()
        try:
            no_results_message = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//h2[contains(text(), 'Procurements found (0)')]"))
            )
            if no_results_message:
                self.logger.log(message="No procurements found. Exiting parse_table function.", category="INFO")
                return
        except TimeoutException:
            pass
        ol_items = WebDriverWait(self.driver, timeout=30).until(
            EC.presence_of_all_elements_located((By.XPATH, "//ol[@id='results']/li"))
        )

        while row_index < len(ol_items):
            if golbal_break:
                self.logger.log(message='Fetched Data within the Published Date', category='INFO')
                return

            try:
                self.td = bigclass.Tenders(WEB_URL_NAME)
                self.set_static_values()
                published_date_element = ol_items[row_index].find_element(By.XPATH,
                                                                          "//span[contains(text(), 'Published:')]/following-sibling::span")

                published_date = published_date_element.text.strip()

                print("Published date:", published_date)

                title_links = ol_items[row_index].find_elements(By.XPATH, ".//h3[@class='result-title']/a")
                if title_links:
                    title_link = title_links[0]
                    self.td.data['tender_title'] = title_link.text
                    title_url = title_link.get_attribute("href")

                # Go to the tender details page
                details_page = self.tander_details_page(url=title_url)

                '''change the below code to based on main page and the details page data available'''
                self.extract_procurement_data()
                row_element = WebDriverWait(self.driver, 20).until(
                    EC.presence_of_element_located((By.XPATH, "//div[@class='col-sm-3']//ul[@class='meta-list']"))
                )
                logger.log("Found row element", category="INFO")

                # Extract Published Date
                try:
                    published_date_element = WebDriverWait(self.driver, 20).until(
                        EC.visibility_of_element_located(
                            (By.XPATH,
                             "//div[@class='col-sm-3']//ul[@class='meta-list']//li[span[contains(text(), 'Published')]]//span[@class='meta-list-item-bold ng-binding']")
                        )
                    )
                    published_date_str = published_date_element.text.strip()

                    try:
                        published_date_obj = datetime.strptime(published_date_str, "%d.%m.%Y %H:%M")
                        published_date_obj = published_date_obj.strftime("%Y/%m/%d")
                        self.td.data['original_published_date'] = published_date_obj
                    except ValueError:
                        logger.log(f"Error: Unable to parse Published Date '{published_date_str}'", category="ERROR")
                        self.td.data['original_published_date'] = None

                except TimeoutException as e:
                    logger.log(f"Error: Timeout while waiting for Published Date element - {str(e)}", category="ERROR")
                    self.td.data["original_published_date"] = "Not Found"

                except NoSuchElementException as e:
                    logger.log(
                        f"Error: Element not found while parsing table (row={row_index}). Moving on to the next one.",
                        category="ERROR", exception=e)
                    row_index += 1
                    continue

                # Extract Submission Date
                try:
                    submission_date_element = WebDriverWait(self.driver, 20).until(
                        EC.visibility_of_element_located(
                            (By.XPATH,
                             "//div[@class='col-sm-3']//ul[@class='meta-list']//li[span[contains(text(), 'Submission of')]]//span[@class='meta-list-item-bold ng-binding']")
                        )
                    )
                    submission_date_str = submission_date_element.text.strip()
                    submission_date = datetime.strptime(submission_date_str, "%d.%m.%Y %H:%M")
                    self.td.data["closing_date"] = submission_date.strftime("%Y/%m/%d")
                    logger.log(f"Submission Date: {self.td.data['closing_date']}", category="INFO")

                except ValueError:
                    logger.log(f"Error: Unable to parse Submission Date '{submission_date_str}'", category="ERROR")
                    self.td.data["closing_date"] = "Not Found"

                try:
                    responsible_person_element = WebDriverWait(self.driver, 10).until(
                        EC.presence_of_element_located(
                            (By.XPATH, "//label[@for='responsiblePerson']//following-sibling::div//p"))
                    ).text.strip()
                    self.td.data['contact_person'] = responsible_person_element
                    self.logger.log(message=f'Successfully scraped contact_person field.{responsible_person_element}', category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping contact_person field.', category='ERROR', exception=e)

                try:
                    estimated_cost_element = WebDriverWait(self.driver, 10).until(
                        EC.visibility_of_element_located(
                            (By.XPATH,
                             "//rhr-form-group//tet-form-row[@element-id='cost']//p[@ng-if='$ctrl.readOnly']")
                        )
                    )

                    estimated_cost = estimated_cost_element.text.strip()

                    self.td.data['estimated_cost'] = estimated_cost
                    self.logger.log(message=f'Successfully scraped estimated cost field: {estimated_cost}',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log("Not found estimated value")
                    self.td.data['estimated_cost'] = "Refer Document"

                try:
                    description_form_row_xpath = "//tet-form-row[@element-id='shortDescription']"
                    description_form_row = WebDriverWait(self.driver, 10).until(
                        EC.presence_of_element_located((By.XPATH, description_form_row_xpath))
                    )
                    label_xpath = ".//label[@for='shortDescription']//span"
                    label_element = description_form_row.find_element(By.XPATH, label_xpath)
                    label_text = label_element.text.strip() if label_element else ""

                    if "Brief description of the contract:" in label_text:
                        description_xpath = ".//tet-textarea//p[@ng-if='$ctrl.readOnly']"
                        description_element = description_form_row.find_element(By.XPATH, description_xpath)
                        description_text = description_element.text.strip() if description_element else ""
                        self.td.data['description'] = description_text
                    self.logger.log(message='Successfully scraped description field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping description field.', category='ERROR', exception=e)

                try:
                    table = WebDriverWait(self.driver, 10).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, "table.table"))
                    )
                    tr_elements = table.find_elements(By.CSS_SELECTOR, "tr.ng-scope")
                    cpv_codes = []
                    for row in tr_elements:
                        first_td = row.find_element(By.TAG_NAME, "td")
                        cpv_text = first_td.text.strip()
                        cpv_code = cpv_text.split(' ')[0]
                        cpv_codes.append(cpv_code)

                    self.td.data['cpv_codes'] = ','.join(cpv_codes)
                    self.logger.log(message='Successfully scraped cpv codes field.', category='DEBUG')

                except Exception as e:
                    self.logger.log(message='Error scraping cpv_codes field.', category='ERROR', exception=e)

                self.td.data['documents'] = self.scrape_all_hrefs(title_url)
                self.clean_data()
                self.json_saver.update(self.td.data)
                self.logger.log(message=f'Document data added to csv: {self.td.data}', category='INFO')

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
                        exception=e)

                    retries -= 1
                    row_index += 1
                    time.sleep(3)

        self.pages_parsed += 1
        self.logger.log(message=f"Pages parsed: {self.pages_parsed}", category='INFO')

        scrape_complete = True

    def scrape_all_hrefs(self, title_url):
        hrefs = []

        try:
            documents_link_xpath = "//a[@class='sub-menu-item ng-scope' and contains(@href, 'documents') and contains(text(), 'Documents')]"

            documents_link = WebDriverWait(self.driver, 30).until(
                EC.element_to_be_clickable((By.XPATH, documents_link_xpath))
            )

            self.driver.execute_script("window.open(arguments[0], '_blank');", documents_link.get_attribute("href"))
            logger.log("Opened 'Documents' link in a new tab.", category="INFO")

            self.goto_tab(-1)
            logger.log("Switched to the new tab.", category="INFO")

            WebDriverWait(self.driver, timeout=20).until(
                EC.presence_of_all_elements_located((By.CLASS_NAME, "table-responsive"))
            )
            logger.log("Found table or div with documents.", category="INFO")

            table_rows = WebDriverWait(self.driver, timeout=20).until(
                EC.presence_of_all_elements_located(
                    (By.XPATH, "//table[@class='table table-hover table-bordered ng-scope ng-table']/tbody/tr"))
            )
            logger.log("Found table with rows.", category="INFO")

            for row_index in range(len(table_rows)):
                try:
                    current_row = table_rows[row_index]
                    row_id = current_row.get_attribute('id')

                    title_link = current_row.find_element(By.XPATH, "td[2]//a")
                    title_href = title_link.get_attribute("href")

                    if title_href:
                        hrefs.append(title_href)
                        logger.log(f"Found title link href: {title_href}", category="INFO")
                    else:
                        logger.log(f"No title link found for row {row_id}.", category="WARNING")

                except Exception as e:
                    logger.log(f"Error extracting data from row {row_index + 1}.")
                    hrefs = title_url


            self.clear_extra_tabs()
            logger.log("Closed the new tab and cleared any extra tabs.", category="INFO")

            logger.log("Switched back to the original tab.", category="INFO")

        except NoSuchWindowException as e:
            logger.log(f"Error: No such window exception encountered")
            hrefs = title_url
        except Exception as e:
            logger.log(f"Error during scrape_all_hrefs:")
            hrefs = title_url
        return hrefs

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
        self.td.data['country'] = "Estonia"
        self.td.data['regions'] = "Northern Europe, Europe "
        self.td.data['emd'] = "Refer Documents"
        self.td.data['funding_agency'] = "Self-Funded"
        self.td.data['address'] = "Estonia"
        self.td.data['email']="Refer Document"
        self.td.data['telephone']="Refer Document"
        self.td.data['fax_number']="Refer Document"
        self.td.data['published_date'] = datetime.now().strftime('%Y/%m/%d')

    def clean_data(self):
        try:
            self.td.cleanup(filler='', translate_fields=['tender_title', 'description','authority_name'])  # 'tender_title','description'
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
            return datetime.strptime(date_str, "%d-%m-%Y").strftime("%Y-%m-%d")
        except ValueError:
            try:
                return datetime.strptime(date_str, "%Y-%m-%d").strftime("%Y-%m-%d")
            except ValueError as e:
                logger.log(f"Error parsing date: {date_str}. Exception: {e}", category="ERROR")
                raise

    def scroll_until_all_loaded(self):
        last_height = self.driver.execute_script("return document.body.scrollHeight")
        while True:
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
            time.sleep(1)
            new_height = self.driver.execute_script("return document.body.scrollHeight")
            if new_height == last_height:
                break
            last_height = new_height

    def extract_procurement_data(self):
        data = {}

        try:

            row_element = WebDriverWait(self.driver, 20).until(
                EC.presence_of_element_located((By.XPATH, "//div[@class='row']"))
            )
            logger.log("Found row element", category="INFO")

            # Extract Reference Number
            try:
                reference_number_element = WebDriverWait(self.driver, 20).until(
                    EC.visibility_of_element_located(
                        (By.XPATH, "//div[@class='row']//li[1]//span[@class='meta-list-item-bold ng-binding']"))
                )
                self.td.data["tender_no"] = reference_number_element.text.strip()
                logger.log(f"Reference Number:  {self.td.data['tender_no']}", category="INFO")
            except TimeoutException as e:
                logger.log(f"Error: Timeout while waiting for Reference Number element - {str(e)}",
                           category="ERROR")
                self.td.data["tender_no"] = "Not Found"

            # Extract Buyer
            try:
                buyer_element = WebDriverWait(self.driver, 20).until(
                    EC.visibility_of_element_located(
                        (By.XPATH, "//div[@class='row']//li[2]//span[@class='meta-list-item-bold ng-binding']"))
                )
                self.td.data["authority_name"] = buyer_element.text.strip()


                logger.log(f"Buyer: {self.td.data['authority_name']}", category="INFO")
            except TimeoutException as e:
                logger.log(f"Error: Timeout while waiting for Buyer element - {str(e)}", category="ERROR")
                self.td.data["authority_name"] = "Not Found"



        except TimeoutException as e:
            logger.log(f"Error: Timeout while waiting for row element - {str(e)}", category="ERROR")

        return data

    def extract_procurement_dates(self):
        data = {}

        try:
            row_element = WebDriverWait(self.driver, 20).until(
                EC.presence_of_element_located((By.XPATH, "//div[@class='col-sm-3']//ul[@class='meta-list']"))
            )
            logger.log("Found row element", category="INFO")

            # Extract Published Date
            try:
                published_date_element = WebDriverWait(self.driver, 20).until(
                    EC.visibility_of_element_located(
                        (By.XPATH,
                         "//div[@class='col-sm-3']//ul[@class='meta-list']//li[span[contains(text(), 'Published')]]//span[@class='meta-list-item-bold ng-binding']")
                    )
                )
                published_date_str = published_date_element.text.strip()
                try:
                    published_date = datetime.strptime(published_date_str, "%d.%m.%Y %H:%M")
                    self.td.data["original_published_date"] = published_date.strftime("%Y/%m/%d")
                    logger.log(f"Published Date: {self.td.data['original_published_date']}", category="INFO")
                except ValueError:
                    logger.log(f"Error: Unable to parse Published Date '{published_date_str}'", category="ERROR")
                    data["original_published_date"] = "Not Found"

            except TimeoutException as e:
                logger.log(f"Error: Timeout while waiting for Published Date element - {str(e)}", category="ERROR")
                data["original_published_date"] = "Not Found"

            # Extract Submission Date
            try:
                submission_date_element = WebDriverWait(self.driver, 20).until(
                    EC.visibility_of_element_located(
                        (By.XPATH,
                         "//div[@class='col-sm-3']//ul[@class='meta-list']//li[span[contains(text(), 'Submission of')]]//span[@class='meta-list-item-bold ng-binding']")
                    )
                )
                submission_date_str = submission_date_element.text.strip()
                try:
                    submission_date = datetime.strptime(submission_date_str, "%d.%m.%Y %H:%M")
                    self.td.data["closing_date"] = submission_date.strftime("%Y/%m/%d")
                    logger.log(f"Submission Date: {self.td.data['closing_date']}", category="INFO")
                except ValueError:
                    logger.log(f"Error: Unable to parse Submission Date '{submission_date_str}'", category="ERROR")
                    self.td.data["closing_date"] = "Not Found"
                    try:
                        published_date = datetime.strptime(data["Published"], "%Y/%m/%d")
                        submission_date = published_date + relativedelta(months=6)
                        data["Submission Date"] = submission_date.strftime("%Y/%m/%d")
                        logger.log(f"Calculated Submission Date (6 months later): {data['Submission Date']}",
                                   category="INFO")
                        self.td.data["closing_date"] = submission_date.strftime("%Y/%m/%d")

                    except ValueError:
                        data["Submission Date"] = "Not Found"
                        logger.log("Error: Invalid Published Date format for calculation.", category="ERROR")

            except TimeoutException as e:
                if "Published" in data and data["Published"] != "Not Found":
                    try:
                        published_date = datetime.strptime(data["Published"], "%Y/%m/%d")
                        submission_date = published_date + relativedelta(months=6)
                        data["Submission Date"] = submission_date.strftime("%Y/%m/%d")
                        logger.log(f"Calculated Submission Date (6 months later): {data['Submission Date']}",
                                   category="INFO")
                        data["Submission Date"] = submission_date.strftime("%Y/%m/%d")

                    except ValueError:
                        data["Submission Date"] = "Not Found"
                        logger.log("Error: Invalid Published Date format for calculation.", category="ERROR")
                else:
                    data["Submission Date"] = "Not Found"

        except TimeoutException as e:
            logger.log(f"Error: Timeout while waiting for row element - {str(e)}", category="ERROR")

        return data

if __name__ == '__main__':
  Scraper()

