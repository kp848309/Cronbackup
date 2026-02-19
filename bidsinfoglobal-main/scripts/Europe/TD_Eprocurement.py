import time
import random
import warnings
import logging
import sys
import os
import re
from datetime import datetime, timedelta
from email.headerregistry import Address

from selenium.webdriver import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException, TimeoutException, ElementClickInterceptedException, \
    StaleElementReferenceException
from googletrans import Translator

# Custom imports
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from bidsinfoglobal import functions as fn, output_json, logs, config

# Configuration
URL = "https://www.eprocurement.gov.cy/epps/viewCFTSAction.do"
WEB_URL_NAME = "eprocurement.gov.cy"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = '%d/%m/%Y'
START_DAYS_AGO = 1
END_DAYS_AGO = 0

# Initialize logger
logger = logs.Logging(SCRIPT_NAME)


class EProcurement:
    def __init__(self):
        self.total_scraped = 0
        self.pages_parsed = 0
        self.json_saver = output_json.DataSaver(SCRIPT_NAME, fields=config.TD_FIELDS)
        self.driver = None
        self.published_from_date = (datetime.now() - timedelta(days=START_DAYS_AGO)).strftime('%d/%m/%Y')
        self.published_to_date = (datetime.now() - timedelta(days=END_DAYS_AGO)).strftime('%d/%m/%Y')
        self.script_name = SCRIPT_NAME
        self.translator = Translator()


        warnings.filterwarnings("ignore", category=FutureWarning)
        logging.basicConfig(level=logging.ERROR)

        self.run_scraper()

    def run_scraper(self):
        try:
            self.driver = self.setup_driver()
            self.load_page()
            self.search_and_scrape()

        except Exception as e:
            logger.log(message="Exception occurred while running the scraper.", category='ERROR', exception=e)
        finally:
            if self.driver:
                self.driver.quit()
            self.json_saver.save_to_json()
            logger.log(f"All data stored as JSON. Scraped {self.total_scraped} tenders.", category='INFO')


    def setup_driver(self):
        try:
            driver = fn.init_chrome_driver(options_list=["--headless"])
            driver.maximize_window()
            logger.log("Chrome driver initialized.", category='INFO')
            return driver
        except Exception as e:
            logger.log("Failed to initialize Chrome driver.", category='CRITICAL', exception=e)
            raise

    def load_page(self, max_retries=3):
        for attempt in range(max_retries):
            try:
                fn.load_page(self.driver, URL)
                logger.log("Page loaded successfully.", category='INFO')
                return
            except TimeoutException as e:
                logger.log("Page load timed out. Retrying...", category='ERROR', exception=e)
            except Exception as e:
                if "ERR_NAME_NOT_RESOLVED" in str(e):
                    logger.log("DNS resolution failed. Retrying...", category='WARNING')
                    time.sleep(3)
                else:
                    logger.log("Failed to load the webpage.", category='CRITICAL', exception=e)
                    break
        logger.log("Max retries reached. Could not load the page.", category='CRITICAL')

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

    def search_setup(self):
        retries = 5
        while retries > 0:
            try:
                cookieBtn = WebDriverWait(self.driver, 20).until(
                    EC.element_to_be_clickable((By.CLASS_NAME, "cookieModalConsent"))
                )
                cookieBtn.click()
                logger.log("Clicked on 'cookiebtn' button", category="INFO")
                time.sleep(5)

                # Click the "English" language button
                english_button = WebDriverWait(self.driver, 10).until(
                    EC.element_to_be_clickable((By.XPATH, "//li[@id='Language']/a[text()='English']"))
                )
                english_button.click()
                logger.log("Clicked on 'English' language button", category="INFO")
                time.sleep(5)

                # Click the "Advanced Search" link
                advanced_search_link = WebDriverWait(self.driver, 10).until(
                    EC.element_to_be_clickable((By.CSS_SELECTOR, "a.SearchPic"))
                )
                advanced_search_link.click()
                logger.log("Clicked on 'Advanced Search' link", category="INFO")
                time.sleep(5)

                start_date_element = WebDriverWait(self.driver, 10).until(
                    EC.visibility_of_element_located((By.ID, "TenderPublicationFromDate"))
                )
                self.driver.execute_script("arguments[0].removeAttribute('readonly');", start_date_element)
                self.driver.execute_script("arguments[0].removeAttribute('disabled');", start_date_element)
                self.published_from_date = self.convert_date_format(self.published_from_date)
                if self.published_from_date:
                    start_date_element.clear()
                    start_date_element.send_keys(self.published_from_date)
                    logger.log(f"Set 'Published From' date to {self.published_from_date}.", category="INFO")

                end_date_element = WebDriverWait(self.driver, 10).until(
                    EC.visibility_of_element_located((By.ID, "TenderPublicationUntilDate"))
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
                    EC.presence_of_element_located((By.CLASS_NAME, "BTN"))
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

    def search_and_scrape(self):
        self.search_setup()
        self.parse_table()
        self.click_back_to_search()
        self.parse_table()

    def click_back_to_search(self):
        retries = 5
        while retries > 0:
            try:

                # Click the "Advanced Search" link
                advanced_search_link = WebDriverWait(self.driver, 10).until(
                    EC.element_to_be_clickable((By.CSS_SELECTOR, "a.SearchPic"))
                )
                advanced_search_link.click()
                logger.log("Clicked on 'Advanced Search' link", category="INFO")
                time.sleep(5)
                status_dropdown = WebDriverWait(self.driver, 10).until(
                    EC.element_to_be_clickable((By.ID, "Status"))
                )
                select = Select(status_dropdown)
                select.select_by_value("prompt.pmc.status.proposal.submission")
                logger.log("Selected 'Submission of proposals (PDA)' option from competition status dropdown.",
                           category="INFO")

                start_date_element = WebDriverWait(self.driver, 10).until(
                    EC.visibility_of_element_located((By.ID, "TenderPublicationFromDate"))
                )
                self.driver.execute_script("arguments[0].removeAttribute('readonly');", start_date_element)
                self.driver.execute_script("arguments[0].removeAttribute('disabled');", start_date_element)
                self.published_from_date = self.convert_date_format(self.published_from_date)
                if self.published_from_date:
                    start_date_element.clear()
                    start_date_element.send_keys(self.published_from_date)
                    logger.log(f"Set 'Published From' date to {self.published_from_date}.", category="INFO")

                end_date_element = WebDriverWait(self.driver, 10).until(
                    EC.visibility_of_element_located((By.ID, "TenderPublicationUntilDate"))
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
                    EC.presence_of_element_located((By.CLASS_NAME, "BTN"))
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

    def parse_table(self):
        retries = 2
        contact_data = {}

        while retries > 0:
            try:
                time.sleep(3)
                # self.scroll_until_all_loaded()
                ol_items = WebDriverWait(self.driver, timeout=30).until(
                    EC.presence_of_all_elements_located((By.XPATH, "//table[@id='T01']/tbody/tr"))
                )
                translator = Translator()

                for item_index, current_item in enumerate(ol_items):
                    try:
                        # item_data = self.extract_item_data(current_item, item_index)
                        # if item_data:
                        #     logger.log(f"Item {item_index + 1} data: {item_data}", category="INFO")

                        closingDate = current_item.find_elements(By.XPATH, "td[6]")
                        if closingDate:
                            closingDate = closingDate[0].text.strip()
                        else:
                            closingDate = "Not available"

                        if closingDate != "Not available":
                            try:
                                original_date = datetime.strptime(closingDate, "%d/%m/%Y %H:%M:%S")
                                closingDate = original_date.strftime("%Y/%m/%d")
                            except ValueError as e:
                                logger.log(f"Error converting closing date: {closingDate}. Error: {e}",
                                           category="ERROR")
                                closingDate = "Invalid date format"

                        logger.log(f"Closing date: {closingDate}", category="INFO")

                        publishedDate = current_item.find_elements(By.XPATH, "td[5]")
                        if publishedDate:
                            publishedDate = publishedDate[0].text.strip()
                        else:
                            publishedDate = "Not available"

                        if publishedDate != "Not available":
                            try:
                                original_date = datetime.strptime(publishedDate, "%d/%m/%Y %H:%M:%S")
                                publishedDate = original_date.strftime("%Y/%m/%d")
                            except ValueError as e:
                                logger.log(f"Error converting closing date: {publishedDate}. Error: {e}",
                                           category="ERROR")
                                publishedDate = "Invalid date format"

                        logger.log(f"publishedDate date: {publishedDate}", category="INFO")

                        title_links = current_item.find_elements(By.XPATH, "td[2]//a")
                        if title_links:
                            title_link = title_links[0]
                            title_text = title_link.text
                            logger.log(f"Item {item_index + 1} title: {title_text}", category="INFO")
                            translated_title = translator.translate(title_text, src='auto', dest='en').text
                            logger.log(f"Translated title: {translated_title}", category="INFO")

                            title_url = title_link.get_attribute("href")
                            self.driver.execute_script("window.open(arguments[0], '_blank');", title_url)

                            new_tab = self.driver.window_handles[-1]
                            self.driver.switch_to.window(new_tab)

                            WebDriverWait(self.driver, 10).until(
                                EC.presence_of_element_located((By.TAG_NAME, "body"))
                            )
                            logger.log(f"New tab opened with procurement details: {title_text}", category="INFO")
                            dl = WebDriverWait(self.driver, timeout=30).until(
                                EC.presence_of_element_located((By.CLASS_NAME, "Grid"))
                            )
                            logger.log('Found element on the new tab.')

                            authority_name_element = self.driver.find_element(By.XPATH,
                                                                              "//dt[contains(text(), 'Name of Contracting Authority')]/following-sibling::dd/a")
                            authority_name_url = authority_name_element.get_attribute('href')
                            authority_name_text = authority_name_element.text.strip()

                            logger.log(f"Authority name: {authority_name_text}", category="INFO")

                            self.driver.execute_script("window.open(arguments[0], '_blank');", authority_name_url)
                            new_tab_authority = self.driver.window_handles[-1]
                            self.driver.switch_to.window(new_tab_authority)

                            WebDriverWait(self.driver, 10).until(
                                EC.presence_of_element_located((By.TAG_NAME, "body"))
                            )
                            logger.log(f"Opened authority page for: {authority_name_text}", category="INFO")
                            authority_data = self.extract_authority_data()
                            contact_data['address'] = authority_data.get("full_address", "Not available")
                            contact_data['email'] = authority_data.get("email", "Not available")
                            contact_data['phone_number'] = authority_data.get("phone_number", "Not available")
                            contact_data['fax'] = authority_data.get("fax", "Not available")


                            self.driver.close()
                            self.driver.switch_to.window(new_tab)

                            contact_data['authority_name'] = translator.translate(authority_name_text, src='auto',
                                                                                  dest='en').text if authority_name_text else "Not available"
                            tender_title = self.driver.find_element(By.XPATH,
                                                                    "//dt[contains(text(), 'Title')]/following-sibling::dd").text.strip()
                            translated_title = translator.translate(tender_title, src='auto', dest='en').text
                            contact_data['tender_title'] = translated_title if translated_title else "Not available"

                            try:
                                tender_no = self.driver.find_element(By.XPATH,
                                                                     "//dt[contains(text(), 'Unique ID')]/following-sibling::dd").text.strip()
                            except NoSuchElementException:
                                try:
                                    tender_no = self.driver.find_element(By.XPATH,
                                                                         "//dt[contains(text(), 'Μοναδικός Αριθμός ΠΔΑ')]/following-sibling::dd").text.strip()
                                except NoSuchElementException:
                                    tender_no = "Not available"

                            contact_data['tender_no'] = tender_no

                            contact_data['uid'] = tender_no

                            description_element = self.driver.find_element(By.XPATH,
                                                                           "//dt[contains(text(), 'Description')]/following-sibling::dd").text.strip()
                            description = translator.translate(description_element, src='auto', dest='en').text
                            contact_data['description'] = description if description else "Not available"

                            cpv_codes = self.driver.find_element(By.XPATH,
                                                                 "//dt[contains(text(), 'CPV Codes')]/following-sibling::dd").text.strip()

                            # Extract only the CPV codes (the part before the hyphen)
                            cpv_code_list = [item.split('-')[0] for item in cpv_codes.split('\n')]

                            # Join the list back into a string, separated by commas or whatever separator you prefer
                            contact_data['cpv_codes'] = ', '.join(cpv_code_list) if cpv_code_list else "null"

                            estimated_value = self.driver.find_element(By.XPATH,
                                                                       "//dt[contains(text(), 'Estimated value')]/following-sibling::dd").text.strip()
                            estimated_value_element=estimated_value+" "+"EURO"
                            contact_data['estimated_value'] = estimated_value_element if estimated_value_element else "Refer Document"

                            logger.log(f"Scraped data from new tab: {contact_data}", category="INFO")

                        self.driver.close()
                        self.driver.switch_to.window(self.driver.window_handles[0])
                        logger.log(f"Closed tab and returned to the main page.", category="INFO")
                        row_data = {
                            'script_name': self.script_name,
                            'tender_type': "Live",
                            'emd':'Refer document',
                            'country': "Cyprus",
                            'contact_person':"Refer document",
                            'regions': "Mediterranean, Southern Europe, Europe",
                            'funding_agency': "Self-Funded",
                            'tender_competition': "Not Specified",
                            'published_date': datetime.now().strftime('%Y/%m/%d'),
                            'address': contact_data['address'],
                            'email': contact_data['email'],
                            'fax_number':contact_data['fax'],
                            'telephone':contact_data['phone_number'],
                            'tender_no': contact_data['tender_no'],
                            'tender_title': contact_data['tender_title'],
                            'authority_name': contact_data['authority_name'],
                            'original_published_date':publishedDate,
                            'closing_date': closingDate,
                            'uid': contact_data['uid'],
                            'documents': title_url,
                            'description': contact_data['description'],
                            'cpv_codes': contact_data['cpv_codes'],
                            'estimated_cost': contact_data['estimated_value']
                        }
                        logger.log(f"Item {translated_title} data: {row_data}", category="INFO")
                        self.json_saver.update(row_data)
                        self.total_scraped += 1
                        logger.log(f"Tender data scraped: {row_data}", category='DEBUG')

                    except Exception as e:
                        logger.log(f"Error extracting data or clicking title in item {item_index + 1}.",
                                   category='ERROR', exception=e)
                        continue

                if not self.goto_next_page():
                    break

            except TimeoutException as e:
                logger.log("No data found...")
                retries -= 1
                if retries > 0:
                    time.sleep(5)
                    continue
                else:
                    logger.log("Ran out of retries. List data isn't loading. TERMINATING SCRIPT.")
                    break

    def translate_text(self, text, target_language='en'):
        try:
            translated = self.translator.translate(text, src='auto', dest=target_language)
            return translated.text
        except Exception as e:
            logger.log(f"Error translating text: {text}. Exception: {e}", category='ERROR')
            return text

    def extract_authority_data(self):
        authority_data = {}

        try:
            dl = WebDriverWait(self.driver, timeout=30).until(
                EC.presence_of_element_located((By.CLASS_NAME, "Grid"))
            )
            logger.log('Found element on the new tab.')

            dl_elements = dl.find_elements(By.TAG_NAME, "dt")

            address_en = postal_code = city_en = country = None

            for dt in dl_elements:
                dd = dt.find_element(By.XPATH, "following-sibling::dd")

                if dd:
                    dd_text = dd.text.strip()
                else:
                    dd_text = "Not available"

                dt_text = dt.text.strip()


                if "Address(EN):" in dt_text:
                    address_en = dd_text
                elif "Postal Code:" in dt_text:
                    postal_code = dd_text
                elif "City(EN):" in dt_text:
                    city_en = dd_text
                elif "Country:" in dt_text:
                    country = dd_text
                elif "Email:" in dt_text:
                    authority_data['email'] = dd_text
                elif "Phone Number:" in dt_text:
                    authority_data['phone_number'] = dd_text
                elif "Fax:" in dt_text:
                    authority_data['fax'] = dd_text

            if all([address_en, postal_code, city_en, country]):
                full_address = f"{address_en}, {postal_code}, {city_en}, {country}"
                authority_data['full_address'] = full_address

            logger.log(f"Extracted authority data: {authority_data}", category="INFO")

        except Exception as e:
            logger.log(f"Error extracting authority data: {e}", category="ERROR", exception=e)

        return authority_data

    def goto_next_page(self):
        try:
            next_button = WebDriverWait(self.driver, timeout=30).until(
                EC.element_to_be_clickable((By.XPATH, "//button[@class='SearchBtn'][@title='Next']"))
            )
            logger.log("Navigating to the next page.", category="INFO")
            next_button.click()
            time.sleep(10)

            WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_all_elements_located((By.XPATH, "//table[@id='T01']/tbody/tr"))
            )
            return True
        except (TimeoutException, NoSuchElementException) as e:
            logger.log("No more pages to scrape. Exiting.", category="INFO", exception=e)
            return False
        except StaleElementReferenceException as e:
            logger.log("Stale element reference detected, retrying.", category="WARNING", exception=e)
            return self.goto_next_page()
        except Exception as e:
            logger.log("Error occurred while trying to navigate to the next page.", category="ERROR", exception=e)
            return False



if __name__ == "__main__":
    EProcurement()

