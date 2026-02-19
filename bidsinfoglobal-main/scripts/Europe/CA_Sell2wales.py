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

# Custom imports
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))
from bidsinfoglobal import functions as fn, output_json, logs, config

# Configuration
URL = "https://www.sell2wales.gov.wales/Search/Search_MainPage.aspx?noticeType=2&location=100"
WEB_URL_NAME = "Sell2Wales"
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
        self.published_from_date = (datetime.now() - timedelta(days=START_DAYS_AGO)).strftime('%d/%m/%Y')
        self.published_to_date = (datetime.now() - timedelta(days=END_DAYS_AGO)).strftime('%d/%m/%Y')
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

    def set_search_criteria(self):
        """Sets search criteria on the site, including notice type and date range."""
        try:
            from_date_input = WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.ID, "ctl00_MainBody_txtPublishedFrom"))
            )
            from_date_input.clear()
            from_date_input.send_keys(self.published_from_date)
            logger.log(f"Set 'Published From' date to {self.published_from_date}.", category='INFO')
            time.sleep(5)

            tenders = WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.ID, "ctl00_MainBody_txtPublishedTo"))
            )
            tenders.click()
            time.sleep(15)

            to_date_input = WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.ID, "ctl00_MainBody_txtPublishedTo"))
            )
            to_date_input.clear()
            to_date_input.send_keys(self.published_to_date)
            logger.log(f"Set 'Published To' date to {self.published_to_date}.", category='INFO')
            time.sleep(5)
            tenders = WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.ID, "lblPublished"))
            )
            tenders.click()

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

    def parse_row_data(self, cell_text, notice_type, link_tag, reference_no, script_name,
                       publication_date=None, contact_info=None, total_value=None, combined_value=None):
        """Parses the row data into a dictionary and includes contact information."""

        try:
            script_name = self.script_name
            crawling_date = datetime.now().strftime(EXISTING_DATE_FORMAT)
            crawling_date_obj = datetime.strptime(crawling_date, "%d/%m/%Y")
            formatted_crawling_date = crawling_date_obj.strftime("%Y/%m/%d")
            value = total_value
            logger.log(f"check total vlaue: {value}")
            tender_title = cell_text.split('\n')[0] if cell_text else None
            logger.log(f"Check the tender title: {tender_title}")

            # Combine tender title and notice type
            combined_title = f"{tender_title}, {notice_type}" if tender_title and notice_type else tender_title or notice_type
            logger.log(f"combine values: {combined_title}")
            data = {
                'title': combined_title,
                'big_ref_no': re.search(r'Reference No:(\S+)', cell_text).group(1) if re.search(r'Reference No:(\S+)',
                                                                                                cell_text) else None,
                'original_awards_publish_date': contact_info.get(
                    'original_awards_publish_date') if contact_info else publication_date,
                'tender_notice_no': reference_no,
                'org_name': contact_info.get('org_name') if contact_info else None,
                'project_location': 'Wales, United Kingdom',
                'regions': 'Northern Europe, Europe',
                'funding_agency': 'Self-Funded',
                'documents': link_tag,
                'script_name': script_name,
                'cpv_codes': contact_info.get('cpv_codes') if contact_info else None,
                'description': combined_value,
                'awards_published_date': formatted_crawling_date,
                'uid': reference_no  # Placeholder, can be set as big_ref_no or another unique value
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
                tenders = WebDriverWait(self.driver, 60).until(
                    EC.presence_of_element_located((By.ID, "ctl00_MainBody_updateSearchPanel"))
                )

                rows = tenders.find_elements(By.CLASS_NAME, "search-result")
                logger.log(f"Found {len(rows)} rows on the page.", category='INFO')

                if not tenders:
                    logger.log("No rows found in the results table.", category='WARNING')
                    return False

                for row in rows:
                    print("Check the rows of row:", row)
                    columns = row.find_elements(By.CLASS_NAME, "notice-title")

                    abstracts = row.find_elements(By.CLASS_NAME, "notice-abstract")

                    # Initialize a variable for the first span text
                    first_span_text = None
                    reference_no = None
                    notice_type = None
                    total_value = None
                    combined_value = None

                    # Iterate through each "notice-abstract" element
                    for abstract in abstracts:
                        # Find all <span> tags inside the abstract element
                        span_tags = abstract.find_elements(By.TAG_NAME, "span")
                        logger.log(f"Found {len(span_tags)} spans", category='INFO')

                        # Check if at least one <span> tag is found
                        if span_tags:
                            logger.log(f"Found spans tags", category='INFO')
                            # Get the text of the first <span> tag
                            first_span_text = span_tags[0].text
                            logger.log(f"Description Found: {first_span_text}")
                        else:
                            print("No <span> tags found in this abstract.")

                        # Find all "notice-property" elements in the row
                        notice_property_elements = row.find_elements(By.CLASS_NAME, "notice-property")

                        for notice_property in notice_property_elements:
                            # Find all <span> elements inside the "notice-property"
                            spans = notice_property.find_elements(By.TAG_NAME, "span")

                            # Check if there are at least two <span> elements (one for "Reference no:" and another for the value)
                            if len(spans) > 1:
                                # Check if the first <span> text is "Reference no:"
                                if "Reference no:" in spans[0].text:
                                    # Get the text of the sibling <span> which contains the reference number
                                    reference_no = spans[1].text
                                    print("Found reference no:", reference_no)
                                    # Check for "Notice Type:"
                                if "Notice Type:" in spans[0].text:
                                    # Get the notice type
                                    notice_type = spans[1].text
                                    logger.log(f"Found Notice Type: {notice_type}.", category='INFO')
                                    break  # Exit the loop once the reference number is found
                            else:
                                print("No sibling span found for reference no.")

                    if len(columns) < 1:
                        logger.log("Row has fewer columns than expected; skipping row.", category='WARNING')
                        continue

                    link_tag = columns[0].get_attribute("href")
                    logger.log(f"Link Href {link_tag}", category='INFO')

                    cell_data = self.parse_row_data(columns[0].text.strip(), notice_type, link_tag,
                                                    reference_no, self.script_name, total_value=total_value, combined_value=combined_value)
                    logger.log(f"Parsed row data: {cell_data}", category='DEBUG')

                    link_element = columns[0].get_attribute("href")
                    if link_element:
                        # link_href = link_element.get_attribute("href")
                        logger.log(f"Found link in second column with href: {link_element}", category='DEBUG')

                        # Attempt to open link and extract info
                        try:
                            self.driver.execute_script(f"window.open('{link_element}', '_blank');")
                            self.driver.switch_to.window(self.driver.window_handles[-1])

                            # Extract contact information from the new page
                            contact_info, total_value, estimated_value = self.extract_contact_info()
                            logger.log(f"Parsed contact information: {contact_info} and total value: {total_value}", category='DEBUG')

                            if total_value:
                                # Combine first_span_text and total_value with a comma separator
                                combined_value = f"{first_span_text}, {total_value}" if first_span_text else total_value
                            elif estimated_value:
                                # If total_value is not available, check for estimated_value
                                combined_value = f"{first_span_text}, {estimated_value}" if first_span_text else estimated_value
                            else:
                                # If neither total_value nor estimated_value is available, use only first_span_text
                                combined_value = first_span_text

                            logger.log(f"Merged value into cell data: {combined_value}", category='INFO')

                            # Now you can include `combined_value` in your `cell_data` dictionary
                            cell_data[
                                'description'] = combined_value  # Assuming you want to store this in the 'description' field

                            # Merge contact_info into cell_data if it's valid
                            if isinstance(contact_info, dict) and contact_info:
                                cell_data.update(contact_info)
                                logger.log(f"Merged contact information into cell data: {cell_data}.", category='INFO')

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

            # Extract Published By
            try:
                published_id = WebDriverWait(self.driver, 60).until(
                    EC.presence_of_element_located(
                        (By.ID, "ctl00_MainBody_lblPublishedBy"))
                )
                logger.log(f"ID of published by text.")

                # Extract and log the text of the publication date
                published_by = published_id.text.strip()
                contact_info['org_name'] = published_by
                logger.log(f"Publication By: {published_by}", category='INFO')
            except TimeoutException:
                contact_info['org_name'] = None
                logger.log("Publication By not found; set to None.", category='WARNING')

            # Extract Published Date
            try:
                published_date_id = WebDriverWait(self.driver, 60).until(
                    EC.presence_of_element_located(
                        (By.ID,
                         "ctl00_MainBody_lblPublicationDate"))
                )
                date_string = published_date_id.text.strip()
                # Convert the string into a datetime object
                date_object = datetime.strptime(date_string, "%d %B %Y")

                # Format the datetime object into the desired format
                formatted_published_date = date_object.strftime("%Y/%m/%d")
                contact_info['original_awards_publish_date'] = formatted_published_date
                logger.log(f"Original Awards Publish Date: {contact_info['original_awards_publish_date']}",
                           category='INFO')
            except TimeoutException:
                contact_info['original_awards_publish_date'] = None
                logger.log("Original Awards Publish Date not found; set to None.", category='WARNING')

            total_value = None
            estimated_value = None

            # Extract Name, Address, Fax
            try:
                full_notice_section = WebDriverWait(self.driver, 180).until(
                    EC.presence_of_element_located((By.ID, "fullnoticetext-tab"))
                )
                logger.log("fullnoticetext-tab is found.")

                full_notice_section.click()
                logger.log("Full notice section is click.", category='INFO')
                time.sleep(15)

                full_notice_section = WebDriverWait(self.driver, 180).until(
                    EC.presence_of_element_located((By.CLASS_NAME, "printable-full-notice-text"))
                )
                logger.log("Printable full notice text class name is found.")

                # Extract Estimated Value/ Total value of the contract/IOT
                try:
                    total_value_element = self.driver.find_element(By.XPATH,
                                                                   ".//h4[contains(text(), 'Total value of the procurement')]/following-sibling::p")

                    total_value = total_value_element.text.strip() if total_value_element else 'Not Available'
                    logger.log(f"Total Value Found: {total_value}")
                except NoSuchElementException:
                    try:
                        estimated_cost_section = self.driver.find_element(By.XPATH,
                                                                          ".//h3[contains(text(), 'Estimated Total Value')]/following-sibling::span")

                        estimated_value = estimated_cost_section.text.strip() if estimated_cost_section else 'Not Available'

                        logger.log(f"found Estimated Value: {estimated_value}", category='INFO')
                    except NoSuchElementException:
                        logger.log("Commodity Codes section not found.", category='WARNING')

                # Extract Commodity Codes
                try:
                    commodity_codes_section = self.driver.find_element(By.XPATH,
                                                                       ".//label[contains(text(), 'Commodity Codes')]/following-sibling::table")
                    logger.log("Found commodity codes")

                    commodity_codes_rows = commodity_codes_section.find_elements(By.XPATH, ".//tr[td]")

                    logger.log("Found tr/td")
                    value_elements = commodity_codes_section.find_elements(By.XPATH, ".//td//span")
                    value_list = [value.text.strip() for value in value_elements if value.text.strip().isdigit()]
                    logger.log(f"found CPV Codes: {value_list}", category='INFO')
                    contact_info['cpv_codes'] = value_list

                    # Initialize an empty list to store the commodity codes and descriptions
                    commodity_codes = []

                    for row in commodity_codes_rows:
                        code_cell = row.find_element(By.XPATH, ".//td[2]//span")

                        commodity_codes.append({
                            'code': code_cell.text.strip() if code_cell else 'Not Available',
                        })
                except NoSuchElementException:
                    logger.log("Commodity Codes section not found.", category='WARNING')

                    try:
                        cpv_code_element = self.driver.find_element(By.XPATH,
                                                                    ".//h4[contains(text(), 'Main CPV code')]/following-sibling::p[1]")

                        cpv_code = cpv_code_element.text.strip() if cpv_code_element else 'Not Available'
                        contact_info['cpv_codes'] = cpv_code

                        print(cpv_code)
                    except NoSuchElementException:
                        logger.log("CPV code not found.", category='WARNING')

                try:
                    authority_details_section = full_notice_section.find_element(By.XPATH,
                                                                                 ".//h2[contains(text(), '1 Authority Details')]")
                    logger.log("find element of h2 tag of Authority Details..")
                    authority_table = authority_details_section.find_element(By.XPATH, ".//ancestor::table")
                    logger.log("find elements of table of ancestor..")
                    # Find all <td> elements within the table
                    # Find all <td> elements within the table
                    d_elements = authority_table.find_elements(By.TAG_NAME, "td")
                    logger.log("Find all <td> elements within the table.")

                    # Extract text from each <td> element, handling cases where some text might be empty or inside nested tags
                    td_text_values = [td.text.strip() for td in d_elements if
                                      td.text.strip() != '']  # Avoid empty td values

                    # Log all the extracted <td> values
                    logger.log(f"Extracted <td> values: {td_text_values}")
                    print("Extracted TD Values:")
                    for i, td_value in enumerate(td_text_values):
                        print(f"TD {i + 1}: {td_value}")

                    # Define the indices for address-related fields
                    td_indices_to_check = {
                        'org_address': {  # Group for address-related fields
                            6: 'official_name',  # 7th <td> corresponds to official_name
                            7: 'address',  # 8th <td> corresponds to address
                            8: 'town',  # 9th <td> corresponds to town
                            9: 'postal_code',  # 10th <td> corresponds to postal_code
                            10: 'country',  # 11th <td> corresponds to country
                        },
                    }

                    # Initialize an empty list to hold the address components
                    org_address = []

                    # Define a list of known unwanted prefixes to remove
                    unwanted_prefixes = ["Postal Address:", "Official Name:", "Town:", "Postal Code:", "Country:"]

                    # Loop through address fields and extract their values
                    for group_name, indices_dict in td_indices_to_check.items():
                        if group_name == 'org_address':
                            print(f"Processing {group_name}...")  # Print which group is being processed
                            for idx, key in indices_dict.items():
                                if len(td_text_values) > idx:  # Ensure the list has enough elements
                                    td_text = td_text_values[idx]  # Get the content from the <td> element
                                    td_text_clean = td_text.replace('\n', ' ').strip()  # Clean newline and extra spaces

                                    # Remove any unwanted prefix (if it exists)
                                    for prefix in unwanted_prefixes:
                                        if td_text_clean.startswith(prefix):
                                            td_text_clean = td_text_clean[len(prefix):].strip()  # Remove the prefix

                                    org_address.append(td_text_clean)  # Append the cleaned value to the address list
                                    logger.log(f"Extracted {key}: {td_text_clean}")  # Log the extracted value
                                    print(f"{key}: {td_text_clean}\n")  # Print the extracted value
                                else:
                                    logger.log(f"There are less than {idx + 1} <td> elements in the table.")
                                    org_address.append(None)  # Append None if the value is missing

                    # Combine the address components into a single string, separated by commas
                    # Ignore empty components (None or empty strings) and ensure commas are correctly placed
                    address_string = ', '.join(
                        comp for comp in org_address if comp)  # Join components, ignoring None and empty strings

                    # Store the combined address in contact_info['address']
                    contact_info['org_address'] = address_string

                    # Print the combined address
                    print(f"Combined address: {contact_info['org_address']}")

                    # Optionally, print all extracted values in contact_info
                    print("\nAll Extracted Contact Info:")
                    for key, value in contact_info.items():
                        print(f"{key}: {value if value else 'Not available'}")

                    # Now directly process the contact fields (outside the group)
                    contact_fields = {
                        11: 'contact_person',
                        12: 'telephone_no',  # 13th <td> corresponds to telephone
                        13: 'email',  # 14th <td> corresponds to email
                        14: 'fax_number',  # 15th <td> corresponds to fax
                    }

                    # Define a dictionary of unwanted prefixes for contact fields
                    contact_field_prefixes = {
                        'contact_person': "For the attention of:",
                        'telephone_no': "Telephone:",
                        'email': "E-Mail:",
                        'fax_number': "Fax:"
                    }

                    # Loop through contact fields and store their values directly in contact_info
                    for idx, key in contact_fields.items():
                        if len(td_text_values) > idx:  # Ensure the list has enough elements
                            td_text = td_text_values[idx]  # Get the content from the <td> element
                            td_text_clean = td_text.strip()  # Clean up the text (remove leading/trailing spaces)

                            # Check if the field has a defined unwanted prefix, and remove it if necessary
                            if key in contact_field_prefixes and td_text_clean.startswith(contact_field_prefixes[key]):
                                td_text_clean = td_text_clean[
                                                len(contact_field_prefixes[key]):].strip()  # Remove the unwanted prefix

                            # If the cleaned text is empty, store an empty string
                            if not td_text_clean:
                                td_text_clean = ""  # Ensure empty value is stored if there's no content

                            # Store the cleaned value in contact_info
                            contact_info[key] = td_text_clean
                            logger.log(f"Extracted {key}: {td_text_clean}")  # Log the extracted value
                            print(f"{key}: {td_text_clean}\n")  # Print the extracted value
                        else:
                            logger.log(f"There are less than {idx + 1} <td> elements in the table.")
                            contact_info[key] = ""  # Store an empty string if the value is missing

                    # Print all extracted values for contact_info
                    print("\nAll Extracted Contact Info:")
                    for key, value in contact_info.items():
                        print(f"{key}: {value if value else 'Not available'}")

                except NoSuchElementException:
                    logger.log("Unable to find '1 Authority Details', trying 'Section I: Contracting authority'.",
                               category='WARNING')

                    # Find all h3 tags within the full_notice_section
                    h3_tags = full_notice_section.find_elements(By.XPATH, ".//h3")
                    logger.log(f"h3_tags found.")

                    # Log all h3 tag texts for debugging or identifying dynamic content
                    for h3 in h3_tags:
                        child_text = h3.text.strip()  # or you can try accessing specific child elements
                        logger.log(f"H3 tag found with child text: {child_text}")
                        # Check if the child text matches the desired header
                        if child_text == "I.1) Name and addresses":
                            logger.log("I.1) Name and addresses Found.", category='INFO')
                            sibling_div = h3.find_element(By.XPATH, "following-sibling::div")
                            if sibling_div:
                                # Find all <p> elements within the sibling <div>
                                p_elements = sibling_div.find_elements(By.TAG_NAME, "p")
                                p_texts = [p.text.strip() for p in p_elements]

                                # Log or print the extracted text
                                logger.log(f"Text found in sibling div <p> tags: {p_texts}")
                                # Assign the first five elements to the address
                                address = ", ".join(p_texts[:5])  # Combine the first five items
                                contact_info['org_address'] = address
                                logger.log(f"Address: {address}")
                                for text in p_texts[5:]:  # Start processing from the 6th item onward
                                    if text.startswith("Contact person:"):
                                        contact_person = text.replace("Contact person:", "").strip()
                                        contact_info['contact_person'] = contact_person
                                        logger.log(f"Contact person: {contact_person}")
                                    elif text.startswith("Telephone:"):
                                        telephone = text.replace("Telephone:", "").strip()
                                        contact_info['telephone_no'] = telephone
                                        logger.log(f"Telephone: {telephone}")
                                    elif text.startswith("E-mail:"):
                                        email = text.replace("E-mail:", "").strip()
                                        contact_info['email'] = email
                                        logger.log(f"Email: {email}")
                            else:
                                logger.log("No sibling <div> found for this <h3>.")
                                print("No sibling <div> found for this <h3>.")

                        if child_text == "II.1) Scope of the procurement":
                            logger.log("II.1) Scope of the procurement Found.", category='INFO')
                            sibling_div = h3.find_element(By.XPATH, "following-sibling::div")

                            if sibling_div:
                                # Find all <h4> elements within the sibling <div>
                                h4_elements = sibling_div.find_elements(By.TAG_NAME, "h4")

                                # Extract the text of all <h4> elements
                                h4_texts = [h4.text.strip() for h4 in h4_elements]

                                # Log or print the extracted text of all <h4> tags
                                logger.log(f"Text found in sibling div <h4> tags: {h4_texts}")

                                # Now, look for the "II.1.2) Main CPV code" h4 and its sibling <p> tag
                                for h4 in h4_elements:
                                    if h4.text.strip() == "II.1.2) Main CPV code":
                                        # Find the sibling <p> tag
                                        sibling_p = h4.find_element(By.XPATH, "following-sibling::p")

                                        if sibling_p:
                                            # Extract and log the text from the <p> sibling tag
                                            p_text = sibling_p.text.strip()
                                            logger.log(f"Text found in Main CPV Code: {p_text}")
                                            contact_info['cpv_codes'] = p_text
                                        else:
                                            contact_info['cpv_codes'] = None
                                    # if h4.text.strip() == "II.1.5) Estimated total value":
                                    #     # Find the sibling <p> tag
                                    #     sibling_p = h4.find_element(By.XPATH, "following-sibling::p")
                                    #
                                    #     if sibling_p:
                                    #         # Extract and log the text from the <p> sibling tag
                                    #         p_text = sibling_p.text.strip()
                                    #         logger.log(f"Text found in Estimated Total Value: {p_text}")
                                    #         contact_info['estimated_cost'] = p_text
                                    #     else:
                                    #         contact_info['estimated_cost'] = None
                            else:
                                logger.log("No sibling <div> found for this <h3>.")
                                print("No sibling <div> found for this <h3>.")
                        else:
                            logger.log("Unable to find required sections.", category='ERROR')
            except TimeoutException:
                # contact_info['authority_name'] = None
                logger.log("Extract Contact Info not found; set to None.", category='WARNING')

            # Extract Contractor Details
            try:
                full_notice_section = WebDriverWait(self.driver, 180).until(
                    EC.presence_of_element_located((By.CLASS_NAME, "printable-full-notice-text"))
                )
                logger.log("Printable full notice text class name is found.")
                try:
                    authority_details_section = full_notice_section.find_element(By.CLASS_NAME,
                                                                                 "PrintSupplier")
                    logger.log("find element of PrintSupplier")
                    # Find all <td> elements within the table
                    d_elements = authority_details_section.find_elements(By.TAG_NAME, "td")
                    logger.log("Find all <td> elements within the table.")
                    # Extract text from each <td> element, handling cases where some text might be empty or inside nested tags
                    td_text_values = [td.text.strip() for td in d_elements if
                                      td.text.strip() != '']  # Avoid empty td values
                    # Log all the extracted <td> values
                    logger.log(f"Extracted <td> values: {td_text_values}")
                    print("Extracted TD Values:")
                    for i, td_value in enumerate(td_text_values):
                        print(f"TD {i + 1}: {td_value}")
                    # Define the indices for address-related fields
                    td_indices_to_check = {
                        'org_address': {  # Group for address-related fields
                            0: 'official_name',  # 7th <td> corresponds to official_name
                            1: 'address',  # 8th <td> corresponds to address
                            2: 'town',  # 9th <td> corresponds to town
                            3: 'postal_code',  # 10th <td> corresponds to postal_code
                            4: 'country',  # 11th <td> corresponds to country
                            5: 'contact',  # 11th <td> corresponds to country
                            6: 'telephone',  # 11th <td> corresponds to country
                            7: 'email',  # 11th <td> corresponds to country
                            8: 'fax',  # 11th <td> corresponds to country
                        },
                    }
                    # Initialize an empty list to hold the address components
                    org_address = []
                    # Define a list of known unwanted prefixes to remove
                    unwanted_prefixes = ["Postal Address:", "Official Name:", "Town:", "Postal Code:", "Country:",
                                         "For the attention of:", "Telephone:", "E-Mail:", "Fax:"]
                    # Loop through address fields and extract their values
                    for group_name, indices_dict in td_indices_to_check.items():
                        if group_name == 'org_address':
                            print(f"Processing {group_name}...")  # Print which group is being processed
                            for idx, key in indices_dict.items():
                                if len(td_text_values) > idx:  # Ensure the list has enough elements
                                    td_text = td_text_values[idx]  # Get the content from the <td> element
                                    td_text_clean = td_text.replace('\n',
                                                                    ' ').strip()  # Clean newline and extra spaces
                                    # Remove any unwanted prefix (if it exists)
                                    for prefix in unwanted_prefixes:
                                        if td_text_clean.startswith(prefix):
                                            td_text_clean = td_text_clean[len(prefix):].strip()  # Remove the prefix
                                    org_address.append(
                                        td_text_clean)  # Append the cleaned value to the address list
                                    logger.log(f"Extracted {key}: {td_text_clean}")  # Log the extracted value
                                    print(f"{key}: {td_text_clean}\n")  # Print the extracted value
                                else:
                                    logger.log(f"There are less than {idx + 1} <td> elements in the table.")
                                    org_address.append(None)  # Append None if the value is missing
                    # Combine the address components into a single string, separated by commas
                    # Ignore empty components (None or empty strings) and ensure commas are correctly placed
                    address_string = ', '.join(
                        comp for comp in org_address if comp)  # Join components, ignoring None and empty strings
                    # Store the combined address in contact_info['address']
                    contact_info['contractor_details'] = address_string
                    # Print the combined address
                    print(f"Combined address: {contact_info['contractor_details']}")
                except NoSuchElementException:
                    logger.log("Unable to find '1 Authority Details', trying 'Section I: Contracting authority'.",
                               category='WARNING')
                    # Find all h3 tags within the full_notice_section
                    h4_tags = full_notice_section.find_elements(By.XPATH, ".//h4")
                    logger.log(f"h4_tags found.")
                    # Log all h3 tag texts for debugging or identifying dynamic content
                    for h4 in h4_tags:
                        child_text = h4.text.strip()  # or you can try accessing specific child elements
                        logger.log(f"H3 tag found with child text: {child_text}")
                        # Check if the child text matches the desired header
                        if child_text == "V.2.3) Name and address of the contractor":
                            logger.log("V.2.3) Name and address of the contractor Found.", category='INFO')
                            sibling_div = h4.find_element(By.XPATH, "following-sibling::div")
                            if sibling_div:
                                # Find all <p> elements within the sibling <div>
                                p_elements = sibling_div.find_elements(By.TAG_NAME, "p")
                                p_texts = [p.text.strip() for p in p_elements]
                                # Log or print the extracted text
                                logger.log(f"Text found in sibling div <p> tags: {p_texts}")
                                # Assign the first five elements to the address
                                address = ", ".join(p_texts[:5])  # Combine the first five items
                                contact_info['contractor_details'] = address
                                logger.log(f"Address: {address}")
                                for text in p_texts[5:]:  # Start processing from the 6th item onward
                                    if text.startswith("Contact person:"):
                                        contact_person = text.replace("Contact person:", "").strip()
                                        contact_info['contact_person'] = contact_person
                                        logger.log(f"Contact person: {contact_person}")
                                    elif text.startswith("Telephone:"):
                                        telephone = text.replace("Telephone:", "").strip()
                                        contact_info['telephone_no'] = telephone
                                        logger.log(f"Telephone: {telephone}")
                                    elif text.startswith("E-mail:"):
                                        email = text.replace("E-mail:", "").strip()
                                        contact_info['email'] = email
                                        logger.log(f"Email: {email}")
                            else:
                                logger.log("No sibling <div> found for this <h3>.")
                                print("No sibling <div> found for this <h3>.")
            except TimeoutException:
                # contact_info['authority_name'] = None
                logger.log("Extract Contact Info not found; set to None.", category='WARNING')

            return contact_info, total_value, estimated_value
        except Exception as e:
            logger.log("Error scraping contact information.", category='ERROR', exception=e)
            return {}, None  # Return empty contact info and None if an error occurs

    def click_next_button(self):
        """Enhanced method to click the 'Next' button for pagination."""
        retries = 3

        for attempt in range(retries):
            try:
                next_button = self.driver.find_element(By.ID, "ctl00_MainBody_updateSearchPanel")
                logger.log("ctl00_MainBody_updateSearchPanel is Found.")

                try:

                    # Locate the element with class 'text-end' inside the parent element
                    text_end_element = next_button.find_element(By.CLASS_NAME, "text-end")
                    logger.log("text-end class is found.")
                except Exception:
                    logger.log("The 'text-end' element is not found; stopping pagination.", category='INFO')
                    return False

                # Locate the button inside the 'text-end' element
                button_element = text_end_element.find_element(By.TAG_NAME, "button")
                logger.log("Button is found.")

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
        PublicContractsScotlandScraper()
    except Exception as e:
        logger.log("Error while running the main script.", category='ERROR', exception=e)

