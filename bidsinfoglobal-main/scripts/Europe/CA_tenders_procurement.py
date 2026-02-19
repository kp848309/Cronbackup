from googletrans import Translator
import urllib.parse
import time
import random
import warnings
import logging
import sys
import os
import re
import requests
from datetime import datetime, timedelta
from selenium.webdriver.chrome import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException, TimeoutException, ElementClickInterceptedException, \
    StaleElementReferenceException
from dateutil.relativedelta import relativedelta

# Custom imports
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from bidsinfoglobal import functions as fn, output_json, logs, config

# Initialize the Translator object
translator = Translator()

# Configuration
URL = "https://tenders.procurement.gov.ge/public/?lang=en"
WEB_URL_NAME = "tendersproc_ge"
SCRIPT_NAME = "CA_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = '%d/%m/%Y'
START_DAYS_AGO = 1
END_DAYS_AGO = 0

# Initialize logger
logger = logs.Logging(SCRIPT_NAME)


class PublicTendersProcurementScraper:

    def __init__(self):
        self.total_scraped = 0
        self.pages_parsed = 0
        self.translator = Translator()
        self.json_saver = output_json.DataSaver(SCRIPT_NAME, fields=config.CA_FIELDS)
        self.driver = None
        self.published_from_date = (datetime.now() - timedelta(days=START_DAYS_AGO)).strftime(EXISTING_DATE_FORMAT)
        self.published_to_date = (datetime.now() - timedelta(days=END_DAYS_AGO)).strftime(EXISTING_DATE_FORMAT)
        logger.log(f"Published date range: {self.published_from_date} to {self.published_to_date}", category='INFO')

        self.script_name = SCRIPT_NAME

        # Suppress non-critical warnings
        warnings.filterwarnings("ignore", category=FutureWarning)
        logging.basicConfig(level=logging.ERROR)

        self.run_scraper()

    def load_page_with_translation(self, url):
        """Loads the webpage through Google Translate for English translation."""
        try:
            # Construct the Google Translate URL
            translate_url = f"https://translate.google.com/translate?sl=auto&tl=en&u={urllib.parse.quote(url)}"
            self.driver.get(translate_url)

            # Wait for the translated page to load
            WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.TAG_NAME, "iframe"))
            )
            logger.log(f"Page loaded with Google Translate {translate_url}.", category='INFO')
        except TimeoutException as e:
            logger.log("Timeout occurred while loading the translated page.", category='ERROR', exception=e)
            raise
        except Exception as e:
            logger.log("Failed to load the page with Google Translate.", category='ERROR', exception=e)
            raise

    def translate_text(self, text, src_lang='auto', dest_lang='en'):
        """Translates the input text from src_lang to dest_lang."""
        try:
            translated = self.translator.translate(text, src=src_lang, dest=dest_lang)
            return translated.text
        except Exception as e:
            logger.log(f"Error in translation: {e}", category="ERROR")
            return None

    def run_scraper(self):
        """Main method to run the scraper."""
        try:
            self.driver = self.setup_driver()
            self.load_page()
            self.set_search_criteria()

            # Only proceed with scraping if the pages are valid
            if not self.scrape_all_pages():
                logger.log("Scraping terminated early due to invalid published date.", category='WARNING')

        except Exception as e:
            logger.log(message="Exception occurred while running the scraper.", category='ERROR', exception=e)
        finally:
            if self.driver:
                self.driver.quit()
            self.json_saver.save_to_json()
            logger.log(f"All data stored as JSON. Scraped {self.total_scraped} tenders.", category='INFO')

    def safe_interact(driver, by, value):
        try:
            element = driver.find_element(by, value)
            # Interact with the element (click, extract text, etc.)
        except StaleElementReferenceException:
            element = driver.find_element(by, value)  # Re-locate the element
            # Retry interaction

    def safe_find_and_interact(driver, by, value, max_retries=3):
        for attempt in range(max_retries):
            try:
                element = driver.find_element(by, value)
                # Interact with the element (e.g., click or extract text)
                return element
            except StaleElementReferenceException:
                logger.log("Stale element encountered, retrying...", category='WARNING')
                time.sleep(1)  # Optional pause before retrying
        logger.log("Failed to interact with element after multiple retries.", category='ERROR')
        return None

    def setup_driver(self):
        """Initializes the Chrome driver in headless mode."""
        try:
            driver = fn.init_chrome_driver(options_list=['--headless', '--disable-gpu',
            '--no-sandbox','--disable-dev-shm-usage'])
            driver.maximize_window()
            logger.log("Chrome driver initialized.", category='INFO')
            return driver
        except Exception as e:
            logger.log("Failed to initialize Chrome driver.", category='CRITICAL', exception=e)
            raise

    def load_page(self, max_retries=3):
        """Loads the main page and retries on failure."""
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

    def set_search_criteria(self, notice_type="Contract awarded"):
        """Sets search criteria on the site, including notice type and date range."""
        try:
            notice_type_options = {
                "Tender announced": "10",
                "Bidding commenced": "20",
                "Bidding completed": "30",
                "Selection/Evaluation": "40",
                "Contract awarded": "140"
            }
            dropdown_value = notice_type_options.get(notice_type.lower(), "140")
            logger.log(f"Setting dropdown value for notice type: {dropdown_value}", category='INFO')

            dropdown = WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.ID, "app_status"))
            )
            select = Select(dropdown)
            select.select_by_value(dropdown_value)
            logger.log(f"Selected notice type: {select.first_selected_option.text}", category='INFO')

            # Locate Search Button using ID
            search_button = WebDriverWait(self.driver, 60).until(
                EC.element_to_be_clickable((By.ID, "search_btn"))
            )
            self.driver.execute_script("arguments[0].click();", search_button)
            logger.log("Clicked the Search Button.", category='INFO')

        except TimeoutException as e:
            logger.log("Failed to set search criteria due to timeout.", category='ERROR', exception=e)
            raise
        except Exception as e:
            logger.log("An error occurred while setting search criteria.", category='ERROR', exception=e)
            raise

    def scrape_all_pages(self):
        time.sleep(15)
        """Iterates through pages and scrapes data."""
        page_num = 1
        while True:
            logger.log(f"Scraping page {page_num}.", category='INFO')

            # If no rows are scraped, or if no "Next" button click is successful, stop the loop
            if not self.scrape_tender_table() or not self.click_next_button():
                break
            page_num += 1
            time.sleep(random.uniform(2, 5))

    def parse_row_data(self, cell_text, script_name, publication_date=None, contact_info=None):
        """Parses the row data into a dictionary and includes contact information."""

        try:
            script_name = self.script_name
            crawling_date = datetime.now().strftime(EXISTING_DATE_FORMAT)
            crawling_date_obj = datetime.strptime(crawling_date, "%d/%m/%Y")
            formatted_crawling_date = crawling_date_obj.strftime("%Y/%m/%d")
            published_date_str = re.search(r'Procurement announcment date: (\d{2}\.\d{2}\.\d{4})',
                                           cell_text).group(1) if re.search(
                r'Procurement announcment date: (\d{2}\.\d{2}\.\d{4})', cell_text) else None
            print("check the published Date:", published_date_str)
            # Convert to datetime object
            date_obj = datetime.strptime(published_date_str, "%d.%m.%Y")

            # Convert to desired format
            formatted_date_str = date_obj.strftime("%d/%m/%Y")
            if formatted_date_str:
                # Parse and format the published date
                published_date = datetime.strptime(formatted_date_str, EXISTING_DATE_FORMAT).strftime('%Y-%m-%d')
                logger.log(f"Check the published Date. {published_date}", category='DEBUG')

                # Calculate and format the threshold date
                threshold_date = (datetime.now() - timedelta(days=START_DAYS_AGO)).strftime('%Y-%m-%d')
                logger.log(f"Check the threshold Date. {threshold_date}", category='DEBUG')

                # Now, both `published_date` and `threshold_date` are strings
                print(f"Published Date: {published_date}, Threshold Date: {threshold_date}")
                if published_date < threshold_date:
                    logger.log(
                        f"Published date {published_date} is older than threshold {threshold_date}. Skipping row.",
                        category='INFO')
                    return None

            data = {
                'big_ref_no': re.search(r'Reference No:(\S+)', cell_text).group(1) if re.search(r'Reference No:(\S+)',
                                                                                                cell_text) else None,
                'original_awards_publish_date': (
                    datetime.strptime(
                        re.search(r'Procurement announcment date: (\d{2}\.\d{2}\.\d{4})', cell_text).group(1),
                        "%d.%m.%Y"
                    ).strftime('%Y/%m/%d') if re.search(r'Procurement announcment date: (\d{2}\.\d{2}\.\d{4})',
                                                        cell_text) else None
                ),
                'tender_notice_no': re.search(r'Announcment number: (\S+)', cell_text).group(1) if re.search(
                    r'Announcment number: (\S+)', cell_text) else 'Refer Documents',
                'org_name': re.search(r'Procuring entities: (.+)', cell_text).group(1) if re.search(
                    r'Procuring entities: (.+)', cell_text) else 'Refer Documents',
                'documents': 'https://tenders.procurement.gov.ge/public/?lang=en',
                'project_location': 'Georgia',
                'regions': 'Eastern Europe, Europe, Western Asia, Asia',
                'funding_agency': 'Self-Funded',
                'script_name': script_name,
                'cpv_codes': contact_info.get('cpv_codes') if contact_info else None,
                'description': contact_info.get('description') if contact_info else 'Refer Documents',
                'awards_published_date': formatted_crawling_date,
                'uid': re.search(r'Announcment number: (\S+)', cell_text).group(1) if re.search(
                    r'Announcment number: (\S+)', cell_text) else 'Refer Documents'
            }

            # Include contact information if provided and in the correct format
            if contact_info and isinstance(contact_info, dict):
                data.update(contact_info)
            else:
                logger.log("Contact information is missing or not in dictionary format.", category='WARNING')

            # Ensure all expected fields are present
            for field in self.json_saver.fields:
                if field not in data:
                    data[field] = None
                    logger.log(f"Field '{field}' missing in parsed data, assigning default None.", category='DEBUG')

            return data
        except Exception as e:
            logger.log("Error occurred while parsing row data.", category='ERROR', exception=e)
            return {}  # Return an empty dictionary to prevent UnboundLocalError

    def scrape_tender_table(self):
        """Scrapes the tender table rows from the current page."""
        retries = 3
        for attempt in range(retries):
            try:
                # Wait until the element with ID 'list_apps_by_subject' is located
                tenders_list = WebDriverWait(self.driver, 60).until(
                    EC.presence_of_element_located((By.ID, "list_apps_by_subject"))
                )
                logger.log("Locate the ID 'list_apps_by_subject'.", category='INFO')

                # Locate all <tr> elements within the tenders_list
                rows = tenders_list.find_elements(By.TAG_NAME, "tr")

                if not rows:
                    logger.log("No rows found in the results table.", category='WARNING')
                    return False

                # Extract and print the text from each <tr> element
                for row in rows:

                    columns = row.find_elements(By.TAG_NAME, "td")

                    if len(columns) < 1:
                        logger.log("Row has fewer columns than expected; skipping row.", category='WARNING')
                        continue

                    cell_data = self.parse_row_data(columns[1].text.strip(), script_name=self.script_name)
                    logger.log(f"Parsed row data: {cell_data}", category='DEBUG')

                    if cell_data is None:
                        logger.log("Parsed row data is None. Breaking the loop.", category='INFO')
                        return False  # Signal the calling function to stop processing

                    # Get the ID of the current <tr> row
                    row_id = row.get_attribute("id")
                    logger.log(f"Row does not have an ID {row_id}; skipping row.", category='WARNING')

                    # Log if the row has no ID
                    if not row_id:
                        logger.log("Row does not have an ID; skipping row.", category='WARNING')
                        continue

                    try:
                        # Execute the onclick JavaScript function of the row
                        row.click()
                        print("Clicking the button on the row ID.")
                        # Extract contact information from the new page
                        contact_info = self.extract_contact_info()
                        logger.log(f"Parsed contact information: {contact_info}", category='DEBUG')
                        # Merge contact_info into cell_data if it's valid
                        if isinstance(contact_info, dict) and contact_info:
                            cell_data.update(contact_info)
                            logger.log("Merged contact information into cell data.", category='INFO')
                        # self.driver.close()
                        # self.driver.switch_to.window(self.driver.window_handles[0])
                    except StaleElementReferenceException:
                        logger.log("StaleElementReferenceException encountered, re-locating elements.",
                                   category='WARNING')
                        continue  # Retry outer loop

                    if cell_data:
                        self.json_saver.update(cell_data)
                        self.total_scraped += 1

                return True
            except StaleElementReferenceException as e:
                logger.log("Error scraping tender table due to stale element. Retrying...", category='ERROR',
                           exception=e)
                time.sleep(1)  # Optional delay before retrying
            except Exception as e:
                logger.log("Error scraping tender table.", category='ERROR', exception=e)
                return False

            return False  # Return False if all attempts fail

    def extract_contact_info(self):
        """Extracts tender details from the page after navigating to link_href."""
        try:
            contact_info = {}

            # Extract CPV Codes
            try:
                print('Check the div container class of id accordion')
                print_area = WebDriverWait(self.driver, 60).until(
                    EC.presence_of_element_located((By.ID, "print_area"))
                )
                # Find the row containing "Deadline for bid submission"
                row = print_area.find_element(By.XPATH, './/tr[td[text()="Procuring category"]]')
                # Find the sibling `td` element and get its text
                deadline_td = row.find_element(By.XPATH, './td[2]')
                cpv_code_text = deadline_td.text
                # Extract the part before the hyphen
                cpv_code = cpv_code_text.split("-")[0].strip()
                print("CPV Codes:", cpv_code)
                contact_info['cpv_codes'] = cpv_code
            except TimeoutException:
                contact_info['cpv_codes'] = None
                logger.log(f"Failed to extract CPV Codes:", category='ERROR')

            # Extract Address, Country, Fax Number
            try:
                print('Check the div container class of id accordion')
                print_area = WebDriverWait(self.driver, 60).until(
                    EC.presence_of_element_located((By.ID, "print_area"))
                )
                logger.log("Located the 'print_area' element successfully.", category='INFO')

                # Find the row containing "Deadline for bid submission"
                row = print_area.find_element(By.XPATH, './/tr[td[text()="Procuring entities"]]')
                logger.log("Find the row containing 'Deadline for bid submission'.", category='INFO')

                # Find the sibling `td` element and get its text
                deadline_td = row.find_element(By.XPATH, './td[2]')
                logger.log("Find the sibling `td` element and get its text", category='INFO')

                a_tag = deadline_td.find_element(By.TAG_NAME, 'a')
                logger.log("Find the sibling `a` element and get its text", category='INFO')

                a_tag.click()
                logger.log("click", category='INFO')

                new_tab = WebDriverWait(self.driver, 60).until(
                    EC.presence_of_element_located((By.ID, "profile_dialog"))
                )
                logger.log("Located the 'print_area' element successfully.", category='INFO')

                # Now, locate the table with class 'ktable with-label' inside 'new_tab'
                table = new_tab.find_element(By.CSS_SELECTOR, "table.ktable.with-label")
                logger.log("Located the 'ktable with-label' table inside 'profile_dialog' successfully.",
                           category='INFO')

                # Find all rows in the table inside the new_tab element
                rows = table.find_elements(By.XPATH, './/tr')
                logger.log("Find all rows in the table inside the new_tab element.", category='INFO')

                # Initialize variables for Address, City, and Country
                address_text = ""
                city_text = ""
                country_text = ""
                # Iterate through rows (assuming you have a list of rows with `row.text` representing the text of each row)
                for row in rows:
                    print("check the for loop is working")
                    row_text = row.text.strip()
                    print("values store:", row_text)

                    if row_text:
                        if "Address" in row_text:
                            address_text = row_text.replace("Address", "").strip()
                            translated_address = self.translate_text(address_text, src_lang='ka', dest_lang='en')
                        elif "City/town/village" in row_text:
                            city_text = row_text.replace("City/town/village", "").strip()
                            translated_city = self.translate_text(city_text, src_lang='ka', dest_lang='en')
                            print(f"Values store: City/town/village {city_text}")
                        elif "Country" in row_text:
                            country_text = row_text.replace("Country", "").strip()
                        elif "Fax" in row_text:
                            # Clean up 'Fax' value to ensure it only contains the number
                            fax_number = row_text.replace("Fax", "").strip()
                            contact_info['fax_number'] = fax_number if fax_number else 'Refer Documents'
                # Construct the address_details list in the desired order
                address_details = [
                    translated_address if address_text else None,
                    translated_city if city_text else None,
                    country_text if country_text else None
                ]

                # Combine into a single string, removing any empty values
                combined_address = ", ".join(filter(None, address_details))  # Filter out None or empty strings
                print("Combined Address Details:", combined_address)

                # Store the combined address in contact_info
                contact_info['org_address'] = combined_address

                # Now contact_info will store all the cleaned contact details
                print("Contact Information:", contact_info)
            except TimeoutException:
                contact_info['org_address'] = 'Refer Documents'
                logger.log(f"Failed to scrape org_address", category='ERROR')

            # Locate class 'ui-dialog-buttonset'
            print_area = WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.CLASS_NAME, "ui-dialog-buttonset"))
            )
            logger.log("Located the 'print_area' element successfully.", category='INFO')

            print_area.click()
            logger.log("click", category='INFO')
            time.sleep(2)

            # Extract '1.1 name of an object of procurement'
            try:
                # Wait for the "ui-id-2" element and locate it
                document_li = WebDriverWait(self.driver, 60).until(
                    EC.presence_of_element_located((By.ID, "application_tabs"))
                )
                logger.log("Located the 'application_tabs' element successfully.", category='INFO')

                # Find all <li> elements inside the #application_tabs element
                li_elements = document_li.find_elements(By.TAG_NAME, "li")

                # Log the number of <li> elements found and their text
                logger.log(f"Number of <li> elements inside 'application_tabs': {len(li_elements)}")

                # Iterate through the <li> elements and extract the text
                for li in li_elements:
                    if li.text.strip() == "Documentation":
                        # Log the action
                        logger.log("Clicking on the 'Documentation' tab.")

                        # Click the <li> element
                        li.click()

                        # Optionally, log the action after clicking
                        logger.log("Clicked on 'Documentation' tab successfully.")

                        # Now, find the 'app_docs' div inside 'ui-tabs-2'
                        app_docs = WebDriverWait(self.driver, 60).until(
                            EC.visibility_of_element_located((By.ID, "app_docs"))
                        )
                        logger.log("Collapse section 'app_docs' is now visible.")

                        # Find all elements with class 'question level1' inside 'app_docs'
                        questions = app_docs.find_elements(By.CSS_SELECTOR, ".question.level1")
                        logger.log("Collapse section '.question.level1' is now visible.")

                        # Iterate through each question and check for the specific ID 'que50'
                        for question in questions:
                            # Check if the current question has the id 'que50'
                            question_id = question.get_attribute("id")
                            logger.log("Collapse section 'id' is now visible.")

                            if question_id == "que50":
                                logger.log(f"Found section with id '{question_id}'")

                                # Find all <div> elements inside this section
                                divs = question.find_elements(By.TAG_NAME, "div")

                                # Log the count of <div> elements
                                logger.log(f"Number of <div> elements inside section '{question_id}': {len(divs)}")

                                div_texts = []  # Initialize an empty list to store the div text values
                                for idx, div in enumerate(divs, start=1):
                                    text_value = div.text.strip()  # Extract the text and strip whitespace
                                    if text_value:  # Only process non-empty text
                                        div_texts.append(text_value)  # Store the value in the list
                                        logger.log(f"Content of div {idx}: {text_value}")  # Log non-empty values

                                # If needed, join the results into a single string separated by commas
                                result = ", ".join(div_texts)
                                print(result)  # Output the combined string
                                title = self.translate_text(result, src_lang='ka', dest_lang='en')
                                contact_info['title'] = title if title else 'Refer Documents'
                        break  # Exit loop after clicking
            except TimeoutException:
                contact_info['title'] = 'Refer Documents'
                logger.log(f"Failed to calculate closing date:", category='ERROR')

            # Description
            try:
                # Wait for the "ui-id-2" element and locate it
                document_li = WebDriverWait(self.driver, 60).until(
                    EC.presence_of_element_located((By.XPATH, "//div[@id='application_tabs']"))
                )
                logger.log("Located the 'application_tabs' element successfully.", category='INFO')

                # Find all <li> elements inside the #application_tabs element
                li_elements = document_li.find_elements(By.XPATH,
                                                        ".//ul[@class='ui-tabs-nav ui-helper-reset ui-helper-clearfix ui-widget-header ui-corner-all']/li")

                # Log the number of <li> elements found and their text
                logger.log(f"Number of <li> elements inside 'application_tabs': {len(li_elements)}")

                # Iterate through the <li> elements and extract the text
                for li in li_elements:
                    if li.text.strip() == "Documentation":
                        # Log the action
                        logger.log("Clicking on the 'Documentation' tab.")

                        # Click the <li> element
                        li.click()

                        # Optionally, log the action after clicking
                        logger.log("Clicked on 'Documentation' tab successfully.")

                        # Now, find the 'app_docs' div inside 'ui-tabs-2'
                        app_docs = WebDriverWait(self.driver, 60).until(
                            EC.visibility_of_element_located((By.ID, "app_docs"))
                        )
                        logger.log("Collapse section 'app_docs' is now visible.")

                        # Find all elements with class 'question level1' inside 'app_docs'
                        # questions = app_docs.find_elements(By.CSS_SELECTOR, ".question.level1")
                        questions = app_docs.find_elements(By.XPATH,
                                                           ".//section[contains(@class, 'question') and contains(@class, 'level1')]")

                        logger.log("Collapse section '.question.level1' is now visible.")

                        # Iterate through each question and check for the specific ID 'que50'
                        for question in questions:
                            # Check if the current question has the id 'que50'
                            question_id = question.get_attribute("id")
                            logger.log("Collapse section 'id' is now visible.")

                            if question_id == "que101":
                                logger.log(f"Found section with id '{question_id}'")

                                # Find all <div> elements inside this section
                                divs = question.find_elements(By.XPATH, ".//div[@class='a']")

                                # Log the count of <div> elements
                                logger.log(f"Number of <div> elements inside section '{question_id}': {len(divs)}")

                                # Initialize a set to store unique text values
                                unique_texts = set()
                                for idx, div in enumerate(divs, start=1):
                                    text_value = div.text.strip()  # Extract the text and strip whitespace
                                    if text_value:  # Only process non-empty text
                                        unique_texts.add(text_value)  # Add to the set to ensure uniqueness
                                        logger.log(f"Content of div {idx}: {text_value}")  # Log non-empty values

                                # If needed, join the results into a single string separated by commas
                                # result = ", ".join(unique_texts)
                                result = ", ".join(unique_texts).replace("\n", ", ")
                                print(result)  # Output the combined string
                                description = self.translate_text(result, src_lang='ka',
                                                                  dest_lang='en')
                                contact_info['description'] = description if description else 'Refer Documents'

                        break  # Exit loop after clicking
            except TimeoutException:
                contact_info['description'] = 'Refer Documents'
                logger.log(f"Failed to calculate closing date:", category='ERROR')

            # Extract '9.1 identity and personal information of the contact person of the Office of tender committee'
            try:
                # Wait for the "ui-id-2" element and locate it
                document_li = WebDriverWait(self.driver, 60).until(
                    EC.presence_of_element_located((By.ID, "application_tabs"))
                )
                logger.log("Located the 'application_tabs' element successfully.", category='INFO')
                # Find all <li> elements inside the #application_tabs element
                li_elements = document_li.find_elements(By.TAG_NAME, "li")
                # Log the number of <li> elements found and their text
                logger.log(f"Number of <li> elements inside 'application_tabs': {len(li_elements)}")
                # Iterate through the <li> elements and extract the text
                for li in li_elements:
                    if li.text.strip() == "Documentation":
                        # Log the action
                        logger.log("Clicking on the 'Documentation' tab of section 9.1.")
                        # Click the <li> element
                        li.click()
                        # Optionally, log the action after clicking
                        logger.log("Clicked on 'Documentation' tab successfully of section 9.1.")
                        # Now, find the 'app_docs' div inside 'ui-tabs-2'
                        app_docs = WebDriverWait(self.driver, 60).until(
                            EC.visibility_of_element_located((By.ID, "app_docs"))
                        )
                        logger.log("Collapse section 'app_docs' is now visible.")
                        # Find all elements with class 'question level1' inside 'app_docs'
                        questions = app_docs.find_elements(By.CSS_SELECTOR, ".question.level1")
                        logger.log("Collapse section '.question.level1' is now visible.")
                        # Iterate through each question and check for the specific ID 'que50'
                        for question in questions:
                            # Check if the current question has the id 'que4500'
                            question_id = question.get_attribute("id")
                            logger.log("Collapse section 'id' is now visible.")
                            if question_id == "que4500":
                                logger.log(f"Found section with id '{question_id}'")
                                # Find all <div> elements inside this section
                                # Find all <div> elements within the section
                                divs = question.find_elements(By.TAG_NAME, "div")
                                logger.log(f"Number of <div> elements inside section '{question_id}': {len(divs)}")
                                first_div_text = ""
                                for idx, div in enumerate(divs, start=1):
                                    text_value = div.text.strip()  # Extract and strip the text from the <div>
                                    if text_value:  # Process only non-empty text
                                        first_div_text = text_value  # Store the first non-empty value
                                        break  # Exit the loop after the first non-empty text
                                # Parse the text using regex to extract contact person, telephone, and email
                                if first_div_text:
                                    # Strict regex pattern to match only valid contact information
                                    pattern = r"(.*?),\s*(\d+),\s*(\S+@\S+)"
                                    # Match the text using the strict regex
                                    match = re.search(pattern, first_div_text)  # Ensure trimming of whitespace
                                    if match:
                                        contact_person = match.group(1).strip()
                                        telephone = match.group(2).strip()
                                        email = match.group(3).strip()
                                        # Remove any trailing ".0" from the telephone number
                                        if telephone.endswith(".0"):
                                            telephone = telephone[:-2]

                                        # Output the results
                                        print(f"Contact Person: {contact_person}")
                                        print(f"Telephone: {telephone}")
                                        print(f"Email: {email}")
                                        telephone_text = int(telephone)
                                        contact_info['telephone_no'] = telephone_text if telephone_text else 'Refer Docuements'
                                        contact_info['email'] = email if email else 'Refer Documents'
                                        contact_person = self.translate_text(contact_person,
                                                                                             src_lang='ka',
                                                                                             dest_lang='en')
                                        contact_info['contact_person'] = contact_person if contact_person else 'Refer Documents'
                                    else:
                                        print("Failed to parse the contact details.")
                                else:
                                    print("No valid text found in the div.")
                        break  # Exit loop after clicking
            except TimeoutException:
                contact_info['email'] = 'Refer Documents'
                contact_info['contact_person'] = 'Refer Documents'
                contact_info['telephone_no'] = 'Refer Documents'
                logger.log(f"Failed to scraped email, contact_person, telephone_no", category='ERROR')

            # Extract Contractor Details
            try:
                # Wait for the "ui-id-2" element and locate it
                document_li = WebDriverWait(self.driver, 60).until(
                    EC.presence_of_element_located((By.ID, "application_tabs"))
                )
                logger.log("Located the 'application_tabs' element successfully.", category='INFO')

                # Find all <li> elements inside the #application_tabs element
                li_elements = document_li.find_elements(By.TAG_NAME, "li")

                # Log the number of <li> elements found and their text
                logger.log(f"Number of <li> elements inside 'application_tabs': {len(li_elements)}")

                # Iterate through the <li> elements and extract the text
                for li in li_elements:
                    if li.text.strip() == "Agreement":
                        # Log the action
                        logger.log("Clicking on the 'Agreement' tab.")

                        # Click the <li> element
                        li.click()

                        # Optionally, log the action after clicking
                        logger.log("Clicked on 'Agreement' tab successfully.")

                        # Now, find the 'app_docs' div inside 'ui-tabs-2'
                        app_docs = WebDriverWait(self.driver, 60).until(
                            EC.visibility_of_element_located((By.ID, "agency_docs"))
                        )
                        logger.log("Collapse section 'agency_docs' is now visible.")

                        # Now, locate the table with class 'ktable with-label' inside 'new_tab'
                        table = app_docs.find_element(By.TAG_NAME, "table")
                        logger.log("Located the Tag Name 'table' successfully.",
                                   category='INFO')

                        # Locate the first <td> within the table
                        first_td = table.find_element(By.TAG_NAME, "td")
                        logger.log("Located the first <td> tag successfully.", category='INFO')

                        # Locate the <a> tag within the first <td>
                        a_tag = first_td.find_element(By.TAG_NAME, "a")
                        logger.log("Located the <a> tag inside the first <td> successfully.", category='INFO')

                        a_tag.click()
                        logger.log("Clicked on 'a' tag successfully.", category='INFO')

                new_tab = WebDriverWait(self.driver, 60).until(
                    EC.presence_of_element_located((By.ID, "profile_dialog"))
                )
                logger.log("Located the 'print_area' element successfully.", category='INFO')

                # Now, locate the table with class 'ktable with-label' inside 'new_tab'
                table = new_tab.find_element(By.CSS_SELECTOR, "table.ktable.with-label")
                logger.log("Located the 'ktable with-label' table inside 'profile_dialog' successfully.",
                           category='INFO')

                # Find all rows in the table inside the new_tab element
                rows = table.find_elements(By.XPATH, './/tr')
                logger.log("Find all rows in the table inside the new_tab element.", category='INFO')

                # Initialize variables for Address, City, and Country
                formatted_supplier = ""
                address_text = ""
                city_text = ""
                country_text = ""
                # Iterate through rows (assuming you have a list of rows with `row.text` representing the text of each row)
                for row in rows:
                    print("check the for loop is working")
                    row_text = row.text.strip()
                    print("values store:", row_text)

                    if row_text:
                        if "Supplier" in row_text:
                            supplier_text = row_text.replace("Supplier", "").strip()
                            # Split into lines, clean them, and rejoin with a comma
                            supplier_lines = [line.strip() for line in supplier_text.split("\n") if line.strip()]
                            formatted_supplier = ", ".join(supplier_lines)
                            translated_supplier = formatted_supplier
                        elif "Address" in row_text:
                            address_text = row_text.replace("Address", "").strip()
                            translated_address = self.translate_text(address_text, src_lang='ka', dest_lang='en')
                        elif "City/town/village" in row_text:
                            city_text = row_text.replace("City/town/village", "").strip()
                            translated_city = self.translate_text(city_text, src_lang='ka', dest_lang='en')
                            print(f"Values store: City/town/village {city_text}")
                        elif "Country" in row_text:
                            country_text = row_text.replace("Country", "").strip()

                # Construct the address_details list in the desired order
                address_details = [
                    translated_supplier if formatted_supplier else None,
                    translated_address if address_text else None,
                    translated_city if city_text else None,
                    country_text if country_text else None
                ]

                # Combine into a single string, removing any empty values
                combined_address = ", ".join(filter(None, address_details))  # Filter out None or empty strings
                print("Combined Address Details:", combined_address)

                # Store the combined address in contact_info
                contact_info['contractor_details'] = combined_address if combined_address else 'Refer Documents'

                # Now contact_info will store all the cleaned contact details
                print("Contact Information:", contact_info)
            except TimeoutException:
                contact_info['contractor_details'] = 'Refer Documents'
                logger.log(f"Failed to calculate closing date:", category='ERROR')

            # Locate class 'ui-dialog-buttonset'
            print_area = WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.CLASS_NAME, "ui-dialog-titlebar-close"))
            )
            logger.log("Located the 'print_area' element successfully.", category='INFO')

            print_area.click()
            logger.log("click", category='INFO')
            time.sleep(2)

            back_button = WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.ID, "back_button_2"))
            )
            logger.log("Located the 'print_area' element successfully.", category='INFO')

            back_button.click()
            logger.log("click", category='INFO')
            time.sleep(2)

            return contact_info
        except Exception as e:
            logger.log("Error scraping contact information.", category='ERROR', exception=e)
            return {}, None  # Return empty contact info and None if an error occurs

    def click_next_button(self):
        """Enhanced method to click the 'Next' button for pagination."""
        retries = 3

        for attempt in range(retries):
            try:
                next_button = self.driver.find_element(By.ID, "btn_next")

                next_button_parent_class = next_button.find_element(By.XPATH, "..").get_attribute("class")

                if "disabled" in next_button_parent_class:
                    logger.log("The 'Next' button is disabled; stopping pagination.", category='INFO')
                    return False

                self.driver.execute_script("arguments[0].scrollIntoView(true);", next_button)
                time.sleep(1)
                self.driver.execute_script("arguments[0].click();", next_button)

                logger.log("Navigated to the next page using JavaScript click.", category='INFO')
                return True
            except (ElementClickInterceptedException, TimeoutException) as e:
                logger.log(f"Error clicking 'Next' button (attempt {attempt + 1}/{retries}): {str(e)}",
                           category='ERROR')
                time.sleep(2)

        logger.log("Failed to click 'Next' button after multiple attempts.", category='ERROR')
        return False


if __name__ == '__main__':
    try:
        PublicTendersProcurementScraper()
    except Exception as e:
        logger.log("Error while running the main script.", category='ERROR', exception=e)

