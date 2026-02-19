import requests
from PyPDF2 import PdfReader
from googletrans import Translator
import time
import random
import warnings
import logging
import sys
import os
import re
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from datetime import datetime, timedelta
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException, TimeoutException, ElementClickInterceptedException, \
    StaleElementReferenceException
from unicodedata import category

# Custom imports
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from bidsinfoglobal import functions as fn, output_json, logs, config

# Configuration
URL = "https://www.base.gov.pt/Base4/pt/search/?type=contratos&texto=&tipo=0&tipocontrato=0&cpv=&aqinfo=&adjudicante=&adjudicataria=&sel_price=price_c1&desdeprecocontrato=&ateprecocontrato=&desdeprecoefectivo=&ateprecoefectivo=&desdeprazoexecucao=&ateprazoexecucao=&sel_date=date_c1&desdedatacontrato=&atedatacontrato=&desdedatapublicacao=&atedatapublicacao=&desdedatafecho=&atedatafecho=&pais=0&distrito=0&concelho=0"
WEB_URL_NAME = "PublicBaseGovernment"
SCRIPT_NAME = "CA_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = '%Y/%m/%d'
START_DAYS_AGO = 1
END_DAYS_AGO = 0

# Initialize logger
logger = logs.Logging(SCRIPT_NAME)


class PublicBaseGovernment:
    def __init__(self):
        self.total_scraped = 0
        self.pages_parsed = 0
        self.json_saver = output_json.DataSaver(SCRIPT_NAME, fields=config.CA_FIELDS)
        self.driver = None
        self.published_from_date = (datetime.now() - timedelta(days=START_DAYS_AGO)).strftime('%Y-%m-%d')
        self.published_to_date = (datetime.now() - timedelta(days=END_DAYS_AGO)).strftime('%Y-%m-%d')
        self.script_name = SCRIPT_NAME

        # Suppress non-critical warnings
        warnings.filterwarnings("ignore", category=FutureWarning)
        logging.basicConfig(level=logging.ERROR)

        self.run_scraper()

    def run_scraper(self):
        """Main method to run the scraper."""
        try:
            self.driver = self.setup_driver()
            self.load_page()
            self.set_search_criteria()
            self.scrape_all_pages()
        except Exception as e:
            logger.log("Exception occurred while running the scraper.", category='ERROR', exception=e)
        finally:
            if self.driver:
                self.driver.quit()
            self.json_saver.save_to_json()  # Save all scraped data at the end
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
        """Initializes the Chrome driver in headless mode with translation enabled."""
        try:
            chrome_options = Options()
            # Add headless mode if needed
            chrome_options.add_argument("--headless")

            # Set language preference to English
            chrome_options.add_argument("--lang=en")
            chrome_options.add_experimental_option("prefs", {
                "translate_whitelists": {"pt": "en"},  # Allow translation from any language to English
                "translate": {"enabled": True}
            })

            driver = webdriver.Chrome(options=chrome_options)
            driver.maximize_window()
            logger.log("Chrome driver initialized with translation enabled.", category='INFO')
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

    def set_search_criteria(self):
        """Sets search criteria on the site, including notice type and date range."""
        try:
            # Locate and click the "Advanced Search" button
            search_advanced_button = WebDriverWait(self.driver, 60).until(
                EC.element_to_be_clickable((By.ID, "advanced_contratos"))
            )
            self.driver.execute_script("arguments[0].click();", search_advanced_button)
            logger.log("Clicked the Search Notices button.", category='INFO')

            # Locate and set the "From" date
            from_date_input = WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.NAME, "desdedatacontrato"))
            )
            from_date_input.clear()
            from_date_input.send_keys(self.published_from_date)
            logger.log(f"Set 'Published From' date to {self.published_from_date}.", category='INFO')

            # Locate and set the "To" date using sibling XPath
            to_date_input = WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located(
                    (By.NAME, "atedatacontrato"))
            )
            to_date_input.clear()
            to_date_input.send_keys(self.published_to_date)
            logger.log(f"Set 'Published To' date to {self.published_to_date}.", category='INFO')

            # Locate and click the "Search" button
            search_button = WebDriverWait(self.driver, 60).until(
                EC.element_to_be_clickable((By.ID, "search_contratos2"))
            )
            self.driver.execute_script("arguments[0].click();", search_button)
            logger.log("Clicked the Search Notices button.", category='INFO')

            # Wait for results to load
            WebDriverWait(self.driver, 60).until(
                EC.invisibility_of_element_located((By.CLASS_NAME, "pcs-updateprogress"))
            )
            logger.log("Search executed and results loaded.", category='INFO')

        except TimeoutException as e:
            logger.log("Failed to set search criteria due to timeout.", category='ERROR', exception=e)
            raise
        except Exception as e:
            logger.log("An error occurred while setting search criteria.", category='ERROR', exception=e)
            raise

    def scrape_all_pages(self):
        """Iterates through pages and scrapes data."""
        page_num = 1
        while True:
            logger.log(f"Scraping page {page_num}.", category='INFO')

            # If no rows are scraped, or if no "Next" button click is successful, stop the loop
            if not self.scrape_tender_table() or not self.click_next_button():
                break
            page_num += 1
            time.sleep(random.uniform(2, 5))

    def parse_row_data(self, cell_text, raw_text, publication_d, authority, contractor_details,
                       contact_info=None):
        """Parses the row data into a dictionary and includes contact information."""

        try:
            script_name = self.script_name
            crawling_date = datetime.now().strftime(EXISTING_DATE_FORMAT)
            publication_d = datetime.strptime(publication_d, "%d-%m-%Y").strftime("%Y/%m/%d")
            logger.log(f"Contact Info at parse_row_data: {contact_info}", category='DEBUG')

            data = {
                'org_name': authority,
                'org_address': contact_info.get('org_address') if contact_info else None,
                'telephone_no': contact_info.get('contact_info') if contact_info else 'Refer Documents',
                'fax_number': contact_info.get('fax_number') if contact_info else 'Refer Documents',
                'title': cell_text.split('\n')[0] if cell_text else None,
                'email': contact_info.get('email') if contact_info else 'Refer Documents',
                'contact_person': contact_info.get('contact_person') if contact_info else 'Refer Documents',
                'big_ref_no': None,
                'documents': 'Refer Documents',
                'bidding_type': None,
                'project_location': 'Portugal',
                'contractor_details': contractor_details,
                'tender_notice_no': contact_info.get('tender_notice_no') if contact_info else None,
                'description': contact_info.get('description') if contact_info else None,
                'sectors': None,
                'regions': 'Southern Europe, Europe',
                'cpv_codes': contact_info.get('cpv_codes') if contact_info else None,
                'funding_agency': 'Self-Funded',
                'original_awards_publish_date': publication_d,
                'awards_published_date': crawling_date,
                'script_name': script_name,
                'uid': contact_info.get('tender_notice_no') if contact_info else None,
            }

            logger.log(f"Parsed Data: {data}", category='DEBUG')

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
        retries = 3
        for attempt in range(retries):
            try:
                table = WebDriverWait(self.driver, 60).until(
                    EC.presence_of_element_located((By.TAG_NAME, "tbody"))
                )
                logger.log(f"Table found: {table.tag_name}", category='INFO')

                rows = table.find_elements(By.CSS_SELECTOR, "tbody tr")
                logger.log(f"Found {len(rows)} rows on the page.", category='INFO')

                if not rows:
                    logger.log("No rows found in the results table.", category='WARNING')
                    return False

                for row in rows:
                    columns = row.find_elements(By.TAG_NAME, "td")
                    if len(columns) < 6:  # Ensure enough columns exist
                        logger.log("Row has fewer columns than expected; skipping row.", category='WARNING')
                        continue

                    raw_text = columns[0].text.strip()
                    authority = columns[2].text.strip()
                    contractor_details = columns[3].text.strip()
                    publication_d = columns[5].text.strip()

                    logger.log(f"Publication Date: {publication_d}", category='INFO')
                    logger.log(f"Authority Name: {authority}", category='INFO')
                    logger.log(f"Contractor Details: {contractor_details}", category='INFO')

                    cell_data = self.parse_row_data(
                        raw_text, raw_text, publication_d, authority, contractor_details
                    )
                    logger.log(f"Parsed row data: {cell_data}", category='DEBUG')

                    link_element = columns[6].find_element(By.TAG_NAME, "a") if columns[6].find_elements(By.TAG_NAME,
                                                                                                         "a") else None
                    if link_element:
                        link_href = link_element.get_attribute("href")
                        logger.log(f"Found link in second column with href: {link_href}", category='DEBUG')

                        try:
                            self.driver.execute_script(f"window.open('{link_href}', '_blank');")
                            self.driver.switch_to.window(self.driver.window_handles[-1])
                            contact_info = self.extract_contact_info()
                            logger.log(f"Parsed contact information: {contact_info}", category='DEBUG')

                            if isinstance(contact_info, dict) and contact_info:
                                cell_data = self.parse_row_data(raw_text, raw_text, publication_d, authority, contractor_details, contact_info=contact_info)

                                cell_data[
                                    'documents'] = link_href
                            else:
                                cell_data = self.parse_row_data(raw_text, raw_text, publication_d, authority, contractor_details)

                                cell_data[
                                    'documents'] = link_href

                            logger.log("Merged contact information into cell data.", category='INFO')

                            self.driver.close()
                            self.driver.switch_to.window(self.driver.window_handles[0])
                        except StaleElementReferenceException:
                            logger.log("StaleElementReferenceException encountered, re-locating elements.",
                                       category='WARNING')
                            continue

                    if cell_data:
                        self.json_saver.update_ca(cell_data)
                        self.total_scraped += 1

                return True
            except Exception as e:
                logger.log("Error scraping tender table.", category='ERROR', exception=e)
                time.sleep(1)

    def extract_contact_info(self):
        """Extracts tender details from the page after navigating to link_href."""
        try:
            contact_info = {}

            # Extract Announcement Number
            try:
                logger.log("Waiting for Tender table", category='INFO')

                # Wait for the table to be visible
                table_element = WebDriverWait(self.driver, 60).until(
                    EC.visibility_of_element_located((By.ID, "no-more-tables-mx767"))
                )
                logger.log(f"Table found: {table_element is not None}", category='INFO')

                # Scroll into view to ensure lazy-loaded rows are visible
                self.driver.execute_script("arguments[0].scrollIntoView(true);", table_element)

                # Wait for rows to appear in the table
                rows = WebDriverWait(self.driver, 10).until(
                    EC.presence_of_all_elements_located((By.CSS_SELECTOR, "#no-more-tables-mx767 tbody tr"))
                )
                logger.log(f"Found {len(rows)} rows on the page.", category='INFO')

                # Loop through each row to find the "Announcement nr." or "Ad number" value
                # Look for "Ad number" or "Announcement nr." across columns
                announcement_no = None
                for row in rows:
                    columns = row.find_elements(By.TAG_NAME, "td")

                    for col in columns:
                        # Log each column's data-title attribute to verify
                        data_title = col.get_attribute("data-title")

                        # Check if "Nº do anúncio" is present in the data-title
                        if "Nº do anúncio" in data_title or "Ad number" in col.text.strip():
                            announcement_no = col.text.strip()
                            logger.log(f"Found Announcement Number: {announcement_no}", category='INFO')
                            break

                    if announcement_no:
                        break

                # Log the result
                if announcement_no:
                    contact_info['tender_notice_no'] = announcement_no
                    logger.log(f"Announcement Number: {contact_info['tender_notice_no']}", category='INFO')
                else:
                    contact_info['tender_notice_no'] = None
                    logger.log("Announcement Number not found; set to None.", category='INFO')
            except TimeoutException:
                contact_info['tender_notice_no'] = None
                logger.log("Tender table not found; set to None.", category='INFO')

            # Extract Description
            try:
                logger.log(f"description", category='INFO')

                # Wait for the Description element
                description_element = WebDriverWait(self.driver, 30).until(
                    EC.presence_of_element_located(
                        (By.CSS_SELECTOR, "td[data-title='Descrição']")
                    )
                )
                logger.log(f"Description found: {description_element}", category='INFO')
                description_text = description_element.text.strip()
                logger.log(f"Description text: {description_text}", category='INFO')

                # Wait for the Contract Value element
                contract_value_element = WebDriverWait(self.driver, 30).until(
                    EC.presence_of_element_located(
                        (By.CSS_SELECTOR, "td[data-title='Preço contratual']")
                    )
                )
                contract_value_text = contract_value_element.text.strip()

                # Merge the Description and Contract Value
                contact_info['description'] = f"{description_text}, {contract_value_text}"
                logger.log(f"description: {contact_info['description']}", category='INFO')
            except TimeoutException:
                contact_info['description'] = None
                logger.log("description or contract value not found; set to None.", category='INFO')

            #Extract Address
            try:
                # Log the start of the process
                logger.log(f"Issuing Entity Link", category='INFO')

                # Wait for the 'Entidade emissora' link to be present and get the link
                issuing_entity = WebDriverWait(self.driver, 30).until(
                    EC.presence_of_element_located(
                        (By.CSS_SELECTOR, "td[data-title='Entidades adjudicantes'] a")
                    )
                )

                # Extract the URL from the href attribute
                link = issuing_entity.get_attribute('href')

                # Navigate to the detailed page with the address
                self.driver.get(link)

                # Wait for the address element to load on the new page
                address_element = WebDriverWait(self.driver, 30).until(
                    EC.presence_of_element_located(
                        (By.CSS_SELECTOR, "td[data-title='Localização da sede']")
                    )
                )

                # Extract the address text
                contact_info['org_address'] = address_element.text
                logger.log(f"Address: {contact_info['org_address']}", category='INFO')

                # Backtrack to the previous page
                self.driver.back()

                # Wait for the previous page to reload and extract remaining data
                # (add any further code here to extract other data from the previous page as needed)
            except TimeoutException:
                # If the element isn't found within the time limit
                contact_info['org_address'] = None
                logger.log("Address not found; set to None.", category='INFO')

            # Extract CPV code
            try:
                logger.log(f"CPV CODE", category='INFO')
                cpv_code_element = WebDriverWait(self.driver, 30).until(
                    EC.presence_of_element_located(
                        (By.CSS_SELECTOR, "td[data-title='CPVs']")
                    )
                )
                contact_info['cpv_codes'] = cpv_code_element.text.strip()
                logger.log(f"CPV Codes: {contact_info['cpv_codes']}", category='INFO')
            except TimeoutException:
                contact_info['cpv_codes'] = None
                logger.log("CPV code not found; set to None.", category='INFO')

            # Extract Telephone, Fax, Email, Contact Person
            try:
                logger.log("Waiting for Tender table", category='INFO')

                # Wait for the table to be visible
                table_element = WebDriverWait(self.driver, 60).until(
                    EC.visibility_of_element_located((By.ID, "no-more-tables-mx767"))
                )
                logger.log(f"Table found: {table_element is not None}", category='INFO')

                # Scroll into view to ensure lazy-loaded rows are visible
                self.driver.execute_script("arguments[0].scrollIntoView(true);", table_element)

                # Wait for rows to appear in the table
                rows = WebDriverWait(self.driver, 10).until(
                    EC.presence_of_all_elements_located((By.CSS_SELECTOR, "#no-more-tables-mx767 tbody tr"))
                )
                logger.log(f"Found {len(rows)} rows on the page.", category='INFO')

                # Loop through each row to find the "Announcement" value
                announcement = None
                announcement_link = None
                for row in rows:
                    columns = row.find_elements(By.TAG_NAME, "td")

                    for col in columns:
                        data_title = col.get_attribute("data-title")
                        if "Anúncio" in data_title:
                            try:
                                link_element = col.find_element(By.TAG_NAME, "a")
                                announcement = link_element.get_attribute("href")
                                logger.log(f"Found Announcement Link: {announcement}", category='INFO')

                                # If we found an announcement link, navigate to it
                                self.driver.get(announcement)

                                announcement_table_element = WebDriverWait(self.driver, 60).until(
                                    EC.visibility_of_element_located((By.ID, "no-more-tables-mx767"))
                                )
                                logger.log(f"Table found: {announcement_table_element is not None}", category='INFO')

                                # Scroll into view to ensure lazy-loaded rows are visible
                                self.driver.execute_script("arguments[0].scrollIntoView(true);",
                                                           announcement_table_element)

                                # Wait for rows to appear in the table
                                a_rows = WebDriverWait(self.driver, 10).until(
                                    EC.presence_of_all_elements_located(
                                        (By.CSS_SELECTOR, "#no-more-tables-mx767 tbody tr"))
                                )
                                logger.log(f"Found {len(a_rows)} rows on the page.", category='INFO')

                                # Loop through each row to find the "Announcement" value
                                for a_row in a_rows:
                                    a_columns = a_row.find_elements(By.TAG_NAME, "td")

                                    for a_col in a_columns:
                                        a_data_title = a_col.get_attribute("data-title")
                                        if "Anúncio" in a_data_title:
                                            a_link_element = a_col.find_element(By.TAG_NAME, "a")
                                            announcement_link = a_link_element.get_attribute("href")
                                            logger.log(f"Found Final Announcement Link: {announcement_link}",
                                                       category='INFO')
                                            break

                                    if announcement_link:
                                        break

                            except NoSuchElementException:
                                # If the anchor element is not found, skip this row and continue
                                logger.log("No announcement link found in this row.", category='INFO')
                                continue

                    if announcement_link:
                        break

                if announcement_link:
                    # Download and process PDF
                    pdf_text = None
                    try:
                        response = requests.get(announcement_link)
                        with open("temp.pdf", "wb") as pdf_file:
                            pdf_file.write(response.content)

                        # Extract text from PDF
                        reader = PdfReader("temp.pdf")
                        pdf_text = "\n".join(page.extract_text() for page in reader.pages)
                        logger.log("PDF text extracted successfully.", category='INFO')
                    except Exception as e:
                        logger.log("Error downloading or reading PDF.", category='ERROR', exception=e)

                    if pdf_text:
                        pdf_text = re.sub(r"\s*\n\s*", " ", pdf_text)

                        # Extract contact details from text using more specific regex
                        contact_info['email'] = re.search(r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}", pdf_text)
                        contact_info['telephone_no'] = re.search(r"Telefone:\s?(\+?\d[\d\s()-]{7,})", pdf_text)
                        contact_info['fax_number'] = re.search(r"Fax:\s?(\+?\d[\d\s()-]{7,})", pdf_text)

                        # Improved regex for contact person to capture full name with potential commas, accents, etc.
                        contact_info['contact_person'] = re.search(r"Pessoa de contacto:\s?([A-Za-zÀ-ÿ\s,]+)", pdf_text)

                        # Extract and clean up the matched values
                        contact_info['email'] = contact_info['email'].group(0) if contact_info['email'] else None
                        contact_info['telephone_no'] = contact_info['telephone_no'].group(1) if contact_info[
                            'telephone_no'] else None
                        contact_info['fax_number'] = contact_info['fax_number'].group(1) if contact_info[
                            'fax_number'] else None
                        # Extract and clean up the matched values
                        contact_info['contact_person'] = contact_info['contact_person'].group(1).strip() if \
                            contact_info['contact_person'] else None

                        # Translate contact person to English
                        translator = Translator()
                        if contact_info['contact_person']:
                            try:
                                translated_contact_person = translator.translate(contact_info['contact_person'],
                                                                                 src='pt', dest='en').text
                                # Strip "Address" if it's at the end of the translated contact person
                                if translated_contact_person.endswith("Address"):
                                    translated_contact_person = translated_contact_person.replace(" Address", "")

                                contact_info['contact_person'] = translated_contact_person.strip()
                                logger.log(f"Translated contact person: {translated_contact_person}", category='INFO')
                            except Exception as e:
                                logger.log("Error during translation of contact person.", category='ERROR', exception=e)
                    else:
                        logger.log("PDF text could not be extracted; contact details set to None.", category='WARNING')
                        contact_info.update(
                            {'email': None, 'telephone_no': None, 'fax_number': None, 'contact_person': None})
                else:
                    logger.log("Announcement link not found.", category='WARNING')
                    # Skip extracting contact details if no announcement link is found
                    contact_info.update(
                        {'email': None, 'telephone_no': None, 'fax_number': None, 'contact_person': None})

            except TimeoutException:
                contact_info.update({'email': None, 'telephone_no': None, 'fax_number': None, 'contact_person': None})
                logger.log("Tender table not found; set to None.", category='INFO')

            return contact_info

        except Exception as e:
            logger.log("Error scraping contact information.", category='ERROR', exception=e)
            return {}, None

    def click_next_button(self):
        """Enhanced method to handle 'Next' button and sibling page buttons for pagination."""
        retries = 3
        wait_time = 30

        for attempt in range(retries):
            try:
                # Wait for any progress overlay to disappear
                WebDriverWait(self.driver, wait_time).until(
                    EC.invisibility_of_element_located((By.CLASS_NAME, "pcs-updateprogress"))
                )
                logger.log("Attempting to locate 'Next' button.", category='DEBUG')

                # Check if the "Next" button exists and is clickable
                try:
                    next_button = self.driver.find_element(By.XPATH, "//span[contains(@class, 'fa-angle-right')]/..")
                    if "disabled" not in next_button.get_attribute("class"):
                        self.driver.execute_script("arguments[0].scrollIntoView(true);", next_button)
                        time.sleep(1)
                        next_button.click()
                        logger.log("Navigated to the next page using 'Next' button.", category='INFO')
                        return True
                    else:
                        logger.log("The 'Next' button is disabled; stopping pagination.", category='INFO')
                        return False

                except NoSuchElementException:
                    logger.log("The 'Next' button is not visible; trying sibling page buttons.", category='INFO')

                    # Locate the current active page button
                    current_page = self.driver.find_element(
                        By.XPATH, "//li[contains(@class, 'active')]/span[contains(@class, 'page-link')]"
                    )
                    current_page_num = int(current_page.text.strip())
                    logger.log(f"Currently on page {current_page_num}.", category='INFO')

                    # Attempt to locate sibling button for the next page
                    next_page_num = current_page_num + 1
                    sibling_buttons = self.driver.find_elements(By.XPATH, "//span[@class='page-link']")

                    for button in sibling_buttons:
                        if button.text.strip() == str(next_page_num):
                            self.driver.execute_script("arguments[0].scrollIntoView(true);", button)
                            time.sleep(1)
                            button.click()
                            logger.log(f"Navigated to page {next_page_num} using sibling page button.", category='INFO')
                            return True

                    # If sibling button not found, log an error
                    logger.log(f"All Pages are Scrapped",
                               category='INFO')

            except (NoSuchElementException, ElementClickInterceptedException, TimeoutException) as e:
                logger.log(f"Error navigating to the next page (attempt {attempt + 1}/{retries}): {str(e)}",
                           category='INFO')
                time.sleep(2)

        return False


if __name__ == '__main__':
    try:
        PublicBaseGovernment()
    except Exception as e:
        logger.log("Error while running the main script.", category='ERROR', exception=e)

