from googletrans import Translator
import urllib.parse
import time
import random
import warnings
import logging
import sys
import os
import re
from datetime import datetime, timedelta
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
URL = "https://info.iub.gov.lv/lv/meklet/pt/_pp/"
WEB_URL_NAME = "InfoIubGov"
SCRIPT_NAME = "CA_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = '%d/%m/%Y'
START_DAYS_AGO = 1
END_DAYS_AGO = 0

# Initialize logger
logger = logs.Logging(SCRIPT_NAME)


class PublicContractsScotlandScraper:
    def __init__(self):
        self.total_scraped = 0
        self.pages_parsed = 0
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

    def load_page_with_translation(self, url):
        """Loads the webpage through Google Translate for English translation."""
        try:
            translate_url = f"https://translate.google.com/translate?sl=auto&tl=en&u={urllib.parse.quote(url)}"
            self.driver.get(translate_url)  # Use self.driver.get instead of self.get
            logger.log(f"Page loaded with Google Translate {translate_url}.", category='INFO')
            logger.log("Page loaded with Google Translate.", category='INFO')
        except Exception as e:
            logger.log("Failed to load the page with Google Translate.", category='ERROR', exception=e)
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
            # Wait for the form to load
            form = WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.ID, "iubsearch-simplesearch-form"))
            )
            logger.log(f"load the id of form", category='INFO')

            # Locate the class 'adv-search-wrapper' inside the form
            adv_search_wrapper = form.find_element(By.CLASS_NAME, "adv-search-wrapper")
            logger.log(f"Locate the class 'adv-search-wrapper' inside the form", category='INFO')

            # Find the 'a' tag inside the 'adv-search-wrapper'
            search_button = adv_search_wrapper.find_element(By.TAG_NAME, "a")
            logger.log(f"Find the 'a' tag inside the 'adv-search-wrapper'", category='INFO')

            # Click the 'a' tag using execute_script
            self.driver.execute_script("arguments[0].click();", search_button)
            logger.log("Clicked on the 'a' tag inside 'adv-search-wrapper'", category='INFO')
            logger.log(f"load the id of form", category='INFO')

            # Wait for and locate the element with ID 'iubsearch-advsearch-form'
            adv_search_form = WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.ID, "iubsearch-advsearch-form"))
            )
            logger.log("Element with ID 'iubsearch-advsearch-form' located successfully", category='INFO')

            # Locate the first 'section' tag with the class 'section' inside 'adv_search_form'
            section = adv_search_form.find_element(By.CLASS_NAME, "section")
            logger.log("Locate the first 'section' tag with the class 'section' inside 'adv_search_form'",
                       category='INFO')

            # Locate the 'section' tag with the class 'inputblock' inside the previously located section
            input_block = section.find_element(By.CLASS_NAME, "inputblock")
            logger.log("Locate the 'section' tag with the class 'inputblock' inside the previously located section",
                       category='INFO')

            # Find the dl element inside the input_block
            dl_tag = section.find_element(By.TAG_NAME, "a")
            logger.log("Located 'dl' tag with class 'select'", category='INFO')

            # Use execute_script to click on the dl element
            self.driver.execute_script("arguments[0].click();", dl_tag)
            logger.log("Clicked on the 'div' tag with class 'select'", category='INFO')

            try:
                # Wait for the dropdown to appear (adjust the CSS selector as necessary)
                dropdown = WebDriverWait(self.driver, 10).until(
                    EC.presence_of_element_located((By.XPATH, "//dd//div//ul"))
                )

                # Find all <li> elements within the dropdown
                li_elements = dropdown.find_elements(By.TAG_NAME, "li")

                # Check if there are at least 4 items
                if len(li_elements) >= 4:
                    fourth_li = li_elements[3]  # 4th element (index 3)

                    # Scroll to the 4th <li> element to make it visible if necessary
                    self.driver.execute_script("arguments[0].scrollIntoView(true);", fourth_li)

                    # Click the 4th <li> element
                    self.driver.execute_script("arguments[0].click();", fourth_li)
                    logger.log("Clicked on the 4th <li> item in the dropdown.", category='INFO')

                    from_date_input = WebDriverWait(self.driver, 60).until(
                        EC.presence_of_element_located((By.ID, "edit-pubdate-from"))
                    )
                    from_date_input.clear()
                    from_date_input.send_keys(self.published_from_date)
                    logger.log(f"Set 'Published From' date to {self.published_from_date}.", category='INFO')

                    to_date_input = WebDriverWait(self.driver, 60).until(
                        EC.presence_of_element_located((By.ID, "edit-pubdate-to"))
                    )
                    to_date_input.clear()
                    to_date_input.send_keys(self.published_to_date)
                    logger.log(f"Set 'Published To' date to {self.published_to_date}.", category='INFO')

                    # Locate the <a> tag with class 'btn_2' and trigger the click event using JavaScript
                    search_adv = WebDriverWait(self.driver, 10).until(
                        EC.presence_of_element_located((By.XPATH, "//a[@class='btn_2']"))
                    )
                    self.driver.execute_script("arguments[0].click();", search_adv)
                    logger.log("Clicked the button.", category='INFO')
                    time.sleep(5)
                    current_url = self.driver.current_url
                    logger.log(f"URL changed to: {current_url}", category='INFO')

                    # If the URL indicates Latvian content, call the load_page_with_translation function
                    self.load_page_with_translation(current_url)
                else:
                    logger.log("Less than 4 items in the dropdown. Cannot select the 4th item.", category='ERROR')

            except Exception as e:
                logger.log(f"An error occurred while interacting with the dropdown: {str(e)}", category='ERROR')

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
            published_date_str = contact_info.get('original_awards_publish_date') if contact_info else publication_date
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
                'title': cell_text.split('\n')[0] if cell_text else None,
                'big_ref_no': re.search(r'Reference No:(\S+)', cell_text).group(1) if re.search(r'Reference No:(\S+)',
                                                                                                cell_text) else None,
                'original_awards_publish_date': published_date_str,
                'tender_notice_no': re.search(r'Reference No:(\S+)', cell_text).group(1) if re.search(r'Reference No:(\S+)',
                                                                                               cell_text) else None,
                'org_name': contact_info.get('organisation_details') if contact_info else None,
                'documents': 'https://info.iub.gov.lv/lv/meklet/pt/_pp/',
                'project_location': 'United Kingdom',
                'regions': 'Baltic, Northern Europe, Europe',
                'funding_agency': 'Self-Funded',
                'script_name': script_name,
                'cpv_codes': contact_info.get('cpv_codes') if contact_info else None,
                'description': contact_info.get('description') if contact_info else None,
                'awards_published_date': crawling_date,
                'uid': None  # Placeholder, can be set as big_ref_no or another unique value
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
                # Wait for the table to be present
                table = WebDriverWait(self.driver, 60).until(
                    EC.presence_of_element_located((By.CLASS_NAME, "data_table"))
                )
                print("Locate the data table class..")

                tbodies = table.find_elements(By.CLASS_NAME, "tr")
                logger.log(f"Found {len(tbodies)} rows in tbody.", category='INFO')

                if not tbodies:
                    logger.log("No rows found in the results table.", category='WARNING')
                    return False

                for row in tbodies:
                    print("Check the rows of row:", row)
                    columns = row.find_elements(By.CLASS_NAME, "col")
                    if len(columns) < 1:
                        logger.log("Row has fewer columns than expected; skipping row.", category='WARNING')
                        continue

                    cell_data = self.parse_row_data(columns[0].text.strip(), script_name=self.script_name)
                    logger.log(f"Parsed row data: {cell_data}", category='DEBUG')

                    link_element = columns[0].find_element(By.TAG_NAME, "a") if columns[0].find_elements(By.TAG_NAME,
                                                                                                         "a") else None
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
                        self.json_saver.update_ca(cell_data)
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

            # Extract Published
            try:
                # Publication Date
                container_div = WebDriverWait(self.driver, 10).until(
                    EC.presence_of_element_located((By.XPATH, "//div[contains(@class, 'container')]"))
                )

                # Inside the container, locate the "row mb-4" class
                row_div = WebDriverWait(self.driver, 10).until(
                    EC.presence_of_element_located((By.XPATH, ".//div[contains(@class, 'row mb-4')]"))
                )

                # Now, locate the "mb-2 mt-3" h6 tag inside "row mb-4" and get its sibling div
                sibling_div = WebDriverWait(self.driver, 10).until(
                    EC.presence_of_element_located(
                        (By.XPATH, ".//h6[contains(@class, 'mb-2 mt-3')]/following-sibling::div"))
                )

                # Extract and log the value inside the sibling div
                original_published_date = sibling_div.text.strip()
                logger.log(f"Publication Date: {original_published_date}", category='INFO')

                contact_info['original_awards_publish_date'] = original_published_date
            except TimeoutException:
                contact_info['original_awards_publish_date'] = None
                logger.log("Timeout waiting for collapse section or accordion body.", category='ERROR')

            # Extract Authority Name,
            try:
                # Wait for the "accordion-root" element and locate it
                accordion_root_au = WebDriverWait(self.driver, 60).until(
                    EC.presence_of_element_located((By.ID, "accordion-root"))
                )
                logger.log("Located the 'accordion-root' element successfully.", category='INFO')

                accordion_header_au = WebDriverWait(accordion_root_au, 60).until(
                    EC.element_to_be_clickable((By.ID, "heading-id-2"))
                )
                logger.log("Located the 'heading-id-2' element successfully.", category='INFO')

                button_au = accordion_header_au.find_element(By.TAG_NAME, "button")
                logger.log("Located the 'button' element successfully.", category='INFO')

                # Ensure the button is visible and scrolled into view
                self.driver.execute_script("arguments[0].scrollIntoView({ block: 'center', inline: 'center' });",
                                           button_au)

                # Wait briefly to ensure no overlays or animations are present
                WebDriverWait(self.driver, 2).until(EC.element_to_be_clickable((By.TAG_NAME, "button")))

                self.driver.execute_script("arguments[0].click();", button_au)
                logger.log("Clicked on the 'Subscriber' accordion button using JavaScript.", category='INFO')

                # Wait for the collapse section to be visible
                collapse_section_au = WebDriverWait(self.driver, 60).until(
                    EC.visibility_of_element_located((By.ID, "collapse-id-2"))
                )
                logger.log("Collapse section 'collapse-id-2' is now visible.", category='INFO')

                accordion_body_au = WebDriverWait(collapse_section_au, 60).until(
                    EC.presence_of_element_located((By.CLASS_NAME, "accordion-body"))
                )
                logger.log("Accordion body is now visible.", category='INFO')

                # Locate all h6 elements with class 'mb-2 mt-3' inside the accordion body
                h6_elements_au = accordion_body_au.find_elements(By.XPATH, ".//h6[contains(@class, 'mb-2 mt-3')]")

                # Define a mapping of h6 texts to dictionary keys
                h6_to_key_map = {
                    "Name of the organization": "org_name",
                    "Country of organization": "project_location",
                    "Contact point for the organization": "email",
                    "Organization street": "org_address"
                }

                # Iterate through h6 elements and find the sibling div text
                for h6_element_au in h6_elements_au:
                    h6_text_au = self.driver.execute_script("return arguments[0].textContent;", h6_element_au).strip()
                    print("Tab Content:", h6_text_au)

                    # Check if the h6 text matches one of the keys in the map
                    if h6_text_au in h6_to_key_map:
                        # Locate the sibling div
                        sibling_div = h6_element_au.find_element(By.XPATH, "following-sibling::div[1]")
                        sibling_text = self.driver.execute_script("return arguments[0].textContent;",
                                                                  sibling_div).strip()
                        print("Tab Content Sibling:", sibling_text)
                        # Map the sibling div text to the appropriate key in the dictionary
                        key = h6_to_key_map[h6_text_au]
                        contact_info[key] = sibling_text

                        # If the key is "address", split and map the values
                        if key == "email":
                            # Regex to extract parts
                            match = re.search(r"^(.*?),\s*([^,]+),\s*(\+\d+)$", sibling_text)
                            if match:
                                contact_info["email"] = match.group(2).strip()
                                contact_info["telephone_no"] = match.group(3).strip()

                        print("Extracted Contact Info:", contact_info)
            except TimeoutException:
                logger.log("Timeout waiting for collapse section or accordion body.", category='ERROR')

            # Extract Purchase Identification Number
            try:
                # Locate the initial element by its ID
                h4_element = WebDriverWait(self.driver, 30).until(
                    EC.presence_of_element_located((By.ID, "collapse-id-3"))
                )

                # Locate the div with class 'accordion-body' inside the found h4_element
                accordion_body = h4_element.find_element(By.CLASS_NAME, "accordion-body")

                # Locate all h6 elements with class 'mb-2 mt-3' inside the accordion body
                h6_elements = accordion_body.find_elements(By.XPATH, ".//h6[contains(@class, 'mb-2 mt-3')]")

                for h6_element in h6_elements:
                    text_content = self.driver.execute_script("return arguments[0].textContent;", h6_element).strip()

                    # Check if the text content matches the desired value
                    if text_content == "Purchase identification number":
                        # Locate the associated div that follows the h6 element
                        sibling_div = h6_element.find_element(By.XPATH, "following-sibling::div")

                        # Retrieve the text content of the div
                        div_text = self.driver.execute_script("return arguments[0].textContent;", sibling_div).strip()

                        # Assign div_text to both tender_no and uid_no in contact_info
                        contact_info['tender_notice_no'] = div_text
                        contact_info['uid'] = div_text
                        break  # Exit loop if the desired element is found
            except TimeoutException:
                contact_info['tender_notice_no'] = None
                contact_info['uid'] = None
                logger.log("Estimated cost not found; set to None.", category='INFO')

            # Extract Description, CPV Codes
            try:
                # Locate the initial element by its ID
                h4_element = WebDriverWait(self.driver, 30).until(
                    EC.presence_of_element_located((By.ID, "collapse-id-4"))
                )

                # Locate the div with class 'accordion-body' inside the found h4_element
                accordion_body = h4_element.find_element(By.CLASS_NAME, "accordion-body")

                # Locate all h6 elements with class 'mb-2 mt-3' inside the accordion body
                h6_elements = accordion_body.find_elements(By.XPATH, ".//h6[contains(@class, 'mb-2 mt-3')]")

                # Define a mapping of h6 texts to dictionary keys
                h6_to_key_map = {
                    "Procurement description": "description",
                    "CPV main code": "cpv_codes"
                }

                # Iterate through h6 elements and find the sibling div text
                for h6_element in h6_elements:
                    h6_text = self.driver.execute_script("return arguments[0].textContent;", h6_element).strip()

                    # Check if the h6 text matches one of the keys in the map
                    if h6_text in h6_to_key_map:
                        # Locate the sibling div
                        sibling_div = h6_element.find_element(By.XPATH, "following-sibling::div[1]")
                        sibling_text = self.driver.execute_script("return arguments[0].textContent;",
                                                                  sibling_div).strip()
                        # Map the sibling div text to the appropriate key in the dictionary
                        contact_info[h6_to_key_map[h6_text]] = sibling_text
            except TimeoutException:
                contact_info['description'] = None
                logger.log("Description not found; set to None.", category='INFO')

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

                next_button = self.driver.find_element(By.CLASS_NAME, "pager")

                nav_div = next_button.find_element(By.CLASS_NAME, "nav")

                next_link = nav_div.find_element(By.CSS_SELECTOR, "a.next")

                next_button_parent_class = next_link.find_element(By.XPATH, "..").get_attribute("class")

                if "disabled" in next_button_parent_class:
                    logger.log("The 'Next' button is disabled; stopping pagination.", category='INFO')
                    return False

                self.driver.execute_script("arguments[0].scrollIntoView(true);", next_link)
                time.sleep(1)
                self.driver.execute_script("arguments[0].click();", next_link)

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
        PublicContractsScotlandScraper()
    except Exception as e:
        logger.log("Error while running the main script.", category='ERROR', exception=e)

