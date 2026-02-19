import time
import random
import warnings
import logging
import sys
import os
import re
from datetime import datetime, timedelta

from selenium.webdriver.chrome import webdriver
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import NoSuchElementException, TimeoutException, ElementClickInterceptedException, \
    StaleElementReferenceException
from dateutil.relativedelta import relativedelta

# Custom imports
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from bidsinfoglobal import functions as fn, output_json, logs, config

# Configuration
URL = "https://doffin.no/search?page=1&type=PLANNING%2CCOMPETITION"
WEB_URL_NAME = "Doffin_no"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = '%d-%m-%Y'
START_DAYS_AGO = 1
END_DAYS_AGO = 0

# Initialize logger
logger = logs.Logging(SCRIPT_NAME)


class PublicDoffinNoScraper:
    def __init__(self):
        self.total_scraped = 0
        self.pages_parsed = 0
        self.json_saver = output_json.DataSaver(SCRIPT_NAME, fields=config.TD_FIELDS)
        self.driver = None
        self.published_from_date = (datetime.now() - timedelta(days=START_DAYS_AGO)).strftime(EXISTING_DATE_FORMAT)
        self.published_to_date = (datetime.now() - timedelta(days=END_DAYS_AGO)).strftime(EXISTING_DATE_FORMAT)
        logger.log(f"Published date range: {self.published_from_date} to {self.published_to_date}", category='INFO')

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
        """Initializes the Chrome driver in headless mode with translation enabled."""
        try:
            chrome_options = Options()
            # Add headless mode if needed
            chrome_options.add_argument("--headless")

            # Set language preference to English
            chrome_options.add_argument("--lang=en")
            chrome_options.add_experimental_option("prefs", {
                "translate_whitelists": {"no": "en"},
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
            from_date_input = WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.XPATH, "//input[@data-cy='datepicker' and @name='Fra']"))
            )
            from_date_input.clear()
            from_date_input.send_keys(self.published_from_date)
            logger.log(f"Set 'Published From' date to {self.published_from_date}.", category='INFO')
            time.sleep(5)

            to_date_input = WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.XPATH, "//input[@data-cy='datepicker' and @name='Til']"))
            )
            to_date_input.clear()
            to_date_input.send_keys(self.published_to_date)
            logger.log(f"Set 'Published To' date to {self.published_to_date}.", category='INFO')
            time.sleep(5)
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

    def parse_row_data(self, cell_text, link_text, description_text, title, script_name, publication_date=None,
                       contact_info=None):
        """Parses the row data into a dictionary and includes contact information."""

        try:
            script_name = self.script_name
            crawling_date = datetime.now().strftime(EXISTING_DATE_FORMAT)
            crawling_date_obj = datetime.strptime(crawling_date, "%d-%m-%Y")
            formatted_crawling_date = crawling_date_obj.strftime("%Y/%m/%d")
            published_date_str = contact_info.get('original_published_date') if contact_info else publication_date
            print("check the published Date:", published_date_str)
            if published_date_str:
                published_date = datetime.strptime(published_date_str, EXISTING_DATE_FORMAT)
                logger.log(f"Check the published Date. {published_date}", category='DEBUG')

                # Compare with threshold date
                threshold_date = datetime.now() - timedelta(days=START_DAYS_AGO)
                logger.log(f"Check the threshold Date. {threshold_date}", category='DEBUG')
                if published_date < threshold_date:
                    logger.log(
                        f"Published date {published_date_str} is older than threshold {threshold_date}. Skipping row.",
                        category='INFO')
                    return None
            data = {
                'authority_name': cell_text.split('\n')[0] if cell_text else 'Refer Documents',
                'big_ref_no': re.search(r'Reference No:(\S+)', cell_text).group(1) if re.search(r'Reference No:(\S+)',
                                                                                                cell_text) else None,
                'original_published_date': published_date_str,
                'closing_date': re.search(r'Deadline Date:(\S+)', cell_text).group(1) if re.search(
                    r'Deadline Date:(\S+)', cell_text) else None,
                'tender_type': 'Live',
                'tender_no': re.search(r'Reference No:(\S+)', cell_text).group(1) if re.search(r'Reference No:(\S+)',
                                                                                               cell_text) else 'Refer Documents',
                'tender_title': title if title else 'Refer Documents',
                'description': description_text if description_text else 'Refer Documents',
                'tender_competition': "Not-Specified",
                'country': 'Norway',
                'regions': 'Northern Europe, Europe',
                'funding_agency': 'Self-Funded',
                'emd': contact_info.get('emd') if contact_info else 'Refer Documents',
                'estimated_cost': contact_info.get('estimated_cost') if contact_info else 'Refer Documents',
                'documents': link_text,
                'script_name': script_name,
                'cpv_codes': contact_info.get('cpv_codes') if contact_info else None,
                'published_date': formatted_crawling_date,
                'uid': 'Refer Documents'  # Placeholder, can be set as big_ref_no or another unique value
            }

            # Include contact information if provided and in the correct format
            if contact_info and isinstance(contact_info, dict):
                data.update(contact_info)
            else:
                logger.log("Contact information is missing or not in dictionary format.", category='WARNING')

            # Assign UID and ensure 'uid' field is populated
            data['uid'] = data['big_ref_no'] if data['big_ref_no'] else None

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
                rows = WebDriverWait(self.driver, timeout=60).until(
                    EC.presence_of_all_elements_located(
                        (By.XPATH, "//ul[@class='_result_list_dx2u4_58']//li"))
                )
                logger.log(f"Parsed rows: {len(rows)}.", )

                if not rows:
                    logger.log("No rows found in the results table.", category='WARNING')
                    return False

                for row in rows:
                    self.driver.execute_script("arguments[0].scrollIntoView(true);", row)
                    time.sleep(2)
                    columns = row.find_elements(By.XPATH, ".//a")
                    if len(columns) < 1:
                        logger.log("Row has fewer columns than expected; skipping row.", category='WARNING')
                        continue
                    try:
                        link_document = columns[0] if columns[0] else None
                        link_text = link_document.get_attribute("href")
                    except TimeoutException:
                        logger.log("Timeout waiting for collapse section or accordion body.", category='ERROR')

                    try:
                        # Extract Title
                        title_p = WebDriverWait(row, timeout=10).until(
                            EC.presence_of_element_located(
                                (By.XPATH, ".//h2[@class='_title_1lwtt_26']")
                            )
                        )
                        title = self.driver.execute_script("return arguments[0].textContent;",
                                                           title_p).strip()
                    except TimeoutException:
                        logger.log("Timeout waiting for collapse section or accordion body.", category='ERROR')

                    try:
                        # Extract Description
                        description_p = WebDriverWait(row, timeout=10).until(
                            EC.presence_of_element_located(
                                (By.XPATH, ".//p[@class='_ingress_1lwtt_33']")
                            )
                        )
                        description_text = self.driver.execute_script("return arguments[0].textContent;",
                                                                      description_p).strip()
                    except TimeoutException:
                        logger.log("Timeout waiting for collapse section or accordion body.", category='ERROR')

                    cell_data = self.parse_row_data(columns[0].text.strip(), link_text, description_text, title,
                                                    self.script_name)
                    logger.log(f"Parsed row data: {cell_data}", category='DEBUG')

                    link_element = columns[0] if columns[0] else None
                    if link_element:
                        link_href = link_element.get_attribute("href")
                        logger.log(f"Found link in second column with href: {link_href}", category='DEBUG')

                        # Attempt to open link and extract info
                        try:
                            self.driver.execute_script(f"window.open('{link_href}', '_blank');")
                            self.driver.switch_to.window(self.driver.window_handles[-1])


                            # Extract contact information from the new page
                            contact_info = self.extract_contact_info()
                            logger.log(f"Parsed contact information: {contact_info}", category='DEBUG')

                            # Merge contact_info into cell_data if it's valid
                            if isinstance(contact_info, dict) and contact_info:
                                cell_data.update(contact_info)
                                logger.log("Merged contact information into cell data.", category='INFO')

                            self.driver.close()
                            self.driver.switch_to.window(self.driver.window_handles[0])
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

            # Extract Original Published Date
            try:
                # Inside the container, locate the "row mb-4" class
                original_date = WebDriverWait(self.driver, 60).until(
                    EC.presence_of_element_located((By.XPATH, "//span[@class='_announcementDate_1aq3l_90']"))
                )
                # Extract and log the value inside the sibling div
                original_published_date = original_date.text.strip()
                # Use regex to find the date in the format dd.mm.yyyy
                match = re.search(r'\d{2}\.\d{2}\.\d{4}', original_published_date)

                # If a match is found, extract the date
                if match:
                    original_published_date = match.group(0)
                    logger.log(f"Original Published Date: {original_published_date}", category='INFO')
                else:
                    logger.log("Original Published Date not found", category='ERROR')
                # Parse the original date string into a datetime object
                parsed_date = datetime.strptime(original_published_date, "%d.%m.%Y")

                # Reformat the datetime object to the desired format
                formatted_original_published_date = parsed_date.strftime("%Y/%m/%d")
                logger.log(f"Original Published Date: {formatted_original_published_date}", category='INFO')
                contact_info['original_published_date'] = formatted_original_published_date
            except TimeoutException:
                contact_info['original_published_date'] = None
                logger.log("Timeout waiting for collapse section or accordion body.", category='ERROR')

            # Extract Closing Date
            try:
                # Inside the container, locate the "row mb-4" class
                offer_date = WebDriverWait(self.driver, 60).until(
                    EC.presence_of_element_located((By.XPATH, "//p[@class='_value_wrapper_1lqj0_142']"))
                )
                # Extract and log the value inside the sibling div
                closing_date = offer_date.text.strip()
                # Split the string to isolate the date part
                date_part = closing_date.split(" / ")[0]  # Extracts "10.02.2025"

                # Parse the date part into a datetime object
                parsed_date = datetime.strptime(date_part, "%d.%m.%Y")

                # Reformat the datetime object to the desired format
                formatted_closing_date = parsed_date.strftime("%Y/%m/%d")
                logger.log(f"Closing Date: {formatted_closing_date}", category='INFO')
                contact_info['closing_date'] = formatted_closing_date
            except TimeoutException:
                # Fallback: calculate 6 months later from today's date
                six_months_later = parsed_date + timedelta(days=180)  # Approximate 6 months
                contact_info['closing_date'] = six_months_later.strftime("%Y/%m/%d")
                logger.log(f"Deadline Date not found; default to six months later: {contact_info['closing_date']}",
                           category='WARNING')

            # Extract Reference Date and Uid
            try:
                # Match the <dt> text and get the sibling <dd> text
                dt_text_to_match = "Reference"
                reference_no = WebDriverWait(self.driver, 60).until(
                    EC.presence_of_element_located(
                        (
                            By.XPATH,
                            f"//dl[@class='_description_list_1lqj0_101']/dt[normalize-space()='Reference']/following-sibling::dd"
                        )
                    )
                ).text

                print(f"Text in <dd> for <dt> '{dt_text_to_match}': {reference_no}")
                contact_info['tender_no'] = reference_no if reference_no else 'Refer Documents'
                contact_info['uid'] = reference_no if reference_no else 'Refer Documents'
            except TimeoutException:
                contact_info['tender_no'] = 'Refer Documents'
                contact_info['uid'] = 'Refer Documents'
                logger.log("Timeout waiting for collapse section or accordion body.", category='ERROR')

            # Extract Estimated Value
            try:
                estimated_class = "Estimated value"
                estimated_cost = WebDriverWait(self.driver, 60).until(
                    EC.presence_of_element_located(
                        (
                            By.XPATH,
                            f"//dl[@class='_description_list_1lqj0_101']/dt[normalize-space()='Estimated value']/following-sibling::dd"
                        )
                    )
                ).text

                print(f"Text in <dd> for <dt> '{estimated_class}': {estimated_cost}")
                if estimated_cost.strip() == "Not specified":
                    contact_info['estimated_cost'] = "Refer Documents"
                else:
                    estimated_cost_value = estimated_cost.strip()
                    contact_info['estimated_cost'] = estimated_cost_value if estimated_cost_value else 'Refer Documents'
            except TimeoutException:
                contact_info['estimated_cost'] = 'Refer Documents'
                logger.log(f"Failed to extract estimated cost.", category='ERROR')

            # Extract address, contact no, and official name
            try:
                # Wait for the main accordion container
                notice_accordion = WebDriverWait(self.driver, 60).until(
                    EC.presence_of_element_located((By.XPATH, "//section[@class='_accordions_1hsdy_39']"))
                )
                logger.log(f"Located the class 'Noticepage_accordions__vq2V5'.", category='INFO')

                # Find all the accordion elements
                accordion_elements = notice_accordion.find_elements(By.XPATH,
                                                                    "//details[contains(@class, '_accordion_35sr9_2')]")
                time.sleep(5)

                # Part 1: Buyer Extraction
                official_name = None  # Store the value of official Name
                for index, accordion_element in enumerate(accordion_elements):
                    try:
                        accordion_title_element = accordion_element.find_element(By.XPATH,
                                                                                 "//h2[@class='_title_35sr9_18']")

                        accordion_title_text = accordion_title_element.text
                        logger.log(f"Accordion {index + 1} title: {accordion_title_text}", category='INFO')

                        if accordion_title_text == "Part 1: Buyer":
                            logger.log(f"Match found: {accordion_title_text}. Clicking on it.", category='INFO')
                            accordion_title_element.click()  # Click the matched accordion title
                            time.sleep(3)  # Wait for the content to load

                            content_element = accordion_element.find_element(By.XPATH,
                                                                             "//div[@class='_content_35sr9_54']")
                            sections = content_element.find_elements(By.XPATH,
                                                                     "//div[@class='_content_container_1gpd8_14']")

                            for section in sections:
                                key_element = section.find_element(By.TAG_NAME, "p")
                                value_element = section.find_elements(By.TAG_NAME, "p")[-1]

                                if "Official name" in key_element.text:
                                    official_name = value_element.text
                                    logger.log(f"Official name found: {official_name}", category='INFO')
                                    break  # Exit the loop after finding the value

                            if official_name:
                                logger.log(f"Successfully stored 'Official name': {official_name}", category='INFO')

                            else:
                                logger.log(f"'Official name' not found in the content.", category='WARN')

                            break  # Exit after processing "Part 1: Buyer"
                    except Exception as e:
                        logger.log(f"Error while processing accordion {index + 1}: {str(e)}", category='ERROR')

                # After extracting official name, click on "Part 8: Businesses"
                target_name = official_name  # Example extracted name
                logger.log(f"Check the target name: {target_name}")

                for index, accordion_element in enumerate(accordion_elements):
                    try:
                        logger.log(f"Check the try block")
                        accordion_title_element = accordion_element.find_element(By.XPATH,
                                                                                 ".//h2[@class='_title_35sr9_18']")
                        logger.log(f"Check the accordion_title_element")
                        accordion_title_text = accordion_title_element.text.strip()
                        logger.log(f"Check the accordion_title_element : {accordion_title_text}")

                        if accordion_title_text == "Part 8: Businesses":
                            logger.log(f"Check the Part 8: Businesses")
                            accordion_title_element.click()
                            logger.log(f"Clicked Part 8: Businesses")
                            time.sleep(3)

                            content_element = accordion_element.find_element(By.XPATH,
                                                                             "//div[@class='_content_35sr9_54']")
                            logger.log(f"Check the content_element")
                            sections = content_element.find_elements(By.XPATH,
                                                                     "//div[@class='_content_container_1gpd8_14']")
                            logger.log(f"Check the sections")

                            business_details = []
                            is_within_range = False

                            for section in sections:
                                logger.log(f"Check the for section loop")
                                try:
                                    logger.log(f"Check the try block")
                                    key_element = section.find_element(By.TAG_NAME, "p")
                                    value_element = section.find_elements(By.TAG_NAME, "p")[-1]

                                    key_text = key_element.text.strip()
                                    value_text = value_element.text.strip()
                                    logger.log(f"Check the accordion_ttile")

                                    # Start extraction when the target_name is found
                                    if key_text == "Official name" and value_text == target_name:
                                        is_within_range = True
                                        logger.log(
                                            f"Found matching official name: {value_text}. Starting data extraction.",
                                            category='INFO')

                                    # Stop extraction if another official_name is found
                                    elif key_text == "Official name" and value_text != target_name and is_within_range:
                                        logger.log("Encountered different official name. Stopping extraction.",
                                                   category='INFO')
                                        break

                                    # If within range, extract the key-value pair
                                    if is_within_range:
                                        business_details.append({'key': key_text, 'value': value_text})
                                        logger.log(f"Extracted key-value pair: {key_text} -> {value_text}",
                                                   category='INFO')

                                except Exception as e:
                                    logger.log(f"Error processing section: {str(e)}", category='ERROR')

                            logger.log(f"Extracted business details within range: {business_details}", category='INFO')

                            # Initialize variables to store the values
                            address = []
                            contact_person = None
                            email = None
                            telephone = None
                            fax = None

                            # Loop through the business_details and assign values to the appropriate variables
                            for item in business_details:
                                key = item['key']
                                value = item['value']

                                if key in ['Postal address', 'City', 'Postal code', 'Sub-unit in land', 'Country']:
                                    address.append(item)
                                elif key == 'Contact point':
                                    contact_person = value
                                elif key == 'Email':
                                    email = value
                                elif key == 'Telephone':
                                    telephone = value
                                elif key == 'Telefax':
                                    fax = value

                            # Format the address as a comma-separated string
                            address_values = [item['value'] for item in address]
                            formatted_address = ', '.join(address_values)
                            contact_info['address'] = formatted_address if formatted_address else 'Refer Documents'
                            contact_info['telephone'] = telephone if telephone else 'Refer Documents'
                            contact_info['fax_number'] = fax if fax else 'Refer Documents'
                            contact_info['email'] = email if email else 'Refer Documents'
                            contact_info['contact_person'] = contact_person if contact_person else 'Refer Documents'

                            # Log the formatted address
                            logger.log(f"Address: {formatted_address}", category='INFO')
                            logger.log(f"Contact Person: {contact_person}", category='INFO')
                            logger.log(f"Email: {email}", category='INFO')
                            logger.log(f"Telephone: {telephone}", category='INFO')
                            logger.log(f"Fax: {fax}", category='INFO')

                            break

                        # break  # Exit after processing "Part 8: Businesses"
                    except Exception as e:
                        logger.log(f"Error while processing accordion {index + 1}: {str(e)}", category='ERROR')

            except TimeoutException:
                logger.log("Timeout waiting for accordion container.", category='ERROR')

            logger.log(f"Extracted contact info: {contact_info}", category='INFO')

            return contact_info
        except Exception as e:
            logger.log("Error scraping contact information.", category='ERROR', exception=e)
            return {}, None  # Return empty contact info and None if an error occurs

    def click_next_button(self):
        """Enhanced method to click the 'Next' button for pagination."""
        retries = 3

        for attempt in range(retries):
            try:
                next_button = self.driver.find_element(By.XPATH, "//nav[@class='_nav_i07zz_1']")
                logger.log("'Pagination_nav__l8JJV' is Found.")

                # Locate the element with class 'text-end' inside the parent element
                text_end_element = next_button.find_element(By.XPATH, ".//ul[@class='_list_wrapper_i07zz_7']")
                logger.log("'Pagination_list_wrapper__Kt4bW' class is found.")

                # Locate the button inside the 'text-end' element
                button_element = text_end_element.find_element(By.XPATH, ".//button[@data-cy='Neste side']")
                logger.log("button_element is found.")

                # Check if the button is disabled by looking for the 'disabled' attribute
                if button_element.get_attribute("disabled") is not None:
                    logger.log("The 'Next' button is disabled; stopping pagination.", category='INFO')
                    return False

                self.driver.execute_script("arguments[0].scrollIntoView(true);", button_element)
                time.sleep(1)
                button_element.click()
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
        PublicDoffinNoScraper()
    except Exception as e:
        logger.log("Error while running the main script.", category='ERROR', exception=e)

