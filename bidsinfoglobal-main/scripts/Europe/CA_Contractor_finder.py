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

from bidsinfoglobal import functions as fn, output_json, logs, config

# Configuration
URL = "https://www.contractsfinder.service.gov.uk/Search/Results"
WEB_URL_NAME = "contracts_gov.uk"
SCRIPT_NAME = "CA_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = '%d/%m/%Y'
START_DAYS_AGO = 1
END_DAYS_AGO = 0

# Initialize logger
logger = logs.Logging(SCRIPT_NAME)


class ContractsFinderScraper:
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

    def set_search_criteria(self):
        """Sets search criteria on the site, including notice type and date range."""
        try:
            sort_select_id = WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.XPATH, "//input[@id='sort_select']"))
            )
            logger.log("Locate the 'sort_select' ID.", category='INFO')
            time.sleep(2)

            # Click on the 'sort_select' dropdown
            sort_select_id.click()
            logger.log("Click on the sort select dropdown.", category='INFO')
            time.sleep(2)

            # Wait for the dropdown with ID 'sort_search_results' to appear
            sort_search_results = WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.XPATH, "//ul[@id='sort_search_results']"))
            )
            logger.log("Locate the 'sort_search_results' ID.", category='INFO')
            time.sleep(2)

            # Locate the desired list item with the specified value and click it
            desired_option = sort_search_results.find_element(By.XPATH, "//li[@value='last_publication:DESC']")
            logger.log("Locate the 'last_publication' ID.", category='INFO')
            time.sleep(2)

            desired_option.click()
            logger.log("Click on the 'last_publication' ID.", category='INFO')
            time.sleep(2)

            # Locate the Checkbox
            checkbox_id = WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.XPATH, "//input[@id='speculative']"))
            )
            logger.log("Locate the 'sort_search_results' ID.", category='INFO')
            time.sleep(2)
            checkbox_id.click()
            logger.log("Clicked on speculative Checkbox", category='INFO')
            time.sleep(2)

            checkbox_id = WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.XPATH, "//input[@id='planning']"))
            )
            logger.log("Locate the 'sort_search_results' ID.", category='INFO')
            checkbox_id.click()
            logger.log("Clicked on speculative Checkbox", category='INFO')
            time.sleep(2)

            checkbox_id = WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.XPATH, "//input[@id='tender']"))
            )
            logger.log("Locate the 'sort_search_results' ID.", category='INFO')
            checkbox_id.click()
            logger.log("Clicked on speculative Checkbox", category='INFO')
            time.sleep(2)

            checkbox_id = WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.XPATH, "//input[@id='awarded']"))
            )
            logger.log("Locate the 'sort_search_results' ID.", category='INFO')
            checkbox_id.click()
            logger.log("Clicked on speculative Checkbox", category='INFO')
            time.sleep(2)

            search_button = WebDriverWait(self.driver, 60).until(
                EC.element_to_be_clickable((By.XPATH, "//h2[@id='daterange_id']"))
            )
            logger.log("Locate the 'sort_search_results' ID.", category='INFO')
            self.driver.execute_script("arguments[0].click();", search_button)
            logger.log("Click on button.", category='INFO')
            time.sleep(2)

            day, month, year = self.published_from_date.split("/")

            # Locate and interact with the day input field
            day_input = WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.XPATH, "//input[@id='published_date_from-day']"))
                # Replace with actual ID for the day field
            )
            logger.log("Locate the 'day_input_id' field.", category='INFO')
            day_input.clear()
            logger.log("Clear the day input field.", category='INFO')
            day_input.send_keys(day)
            logger.log(f"Set day to {day}.", category='INFO')

            # Locate and interact with the month input field
            month_input = WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.XPATH, "//input[@id='published_date_from-month']"))
                # Replace with actual ID for the month field
            )
            logger.log("Locate the 'month_input_id' field.", category='INFO')
            month_input.clear()
            logger.log("Clear the month input field.", category='INFO')
            month_input.send_keys(month)
            logger.log(f"Set month to {month}.", category='INFO')

            # Locate and interact with the year input field
            year_input = WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.XPATH, "//input[@id='published_date_from-year']"))
                # Replace with actual ID for the year field
            )
            logger.log("Locate the 'year_input_id' field.", category='INFO')
            year_input.clear()
            logger.log("Clear the year input field.", category='INFO')
            year_input.send_keys(year)
            logger.log(f"Set year to {year}.", category='INFO')

            day, month, year = self.published_to_date.split("/")

            # Locate and interact with the day input field
            day_input = WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.XPATH, "//input[@id='published_date_to-day']"))
                # Replace with actual ID for the day field
            )
            logger.log("Locate the 'day_input_id' field.", category='INFO')
            day_input.clear()
            logger.log("Clear the day input field.", category='INFO')
            day_input.send_keys(day)
            logger.log(f"Set day to {day}.", category='INFO')

            # Locate and interact with the month input field
            month_input = WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.XPATH, "//input[@id='published_date_to-month']"))
                # Replace with actual ID for the month field
            )
            logger.log("Locate the 'month_input_id' field.", category='INFO')
            month_input.clear()
            logger.log("Clear the month input field.", category='INFO')
            month_input.send_keys(month)
            logger.log(f"Set month to {month}.", category='INFO')

            # Locate and interact with the year input field
            year_input = WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.XPATH, "//input[@id='published_date_to-year']"))
                # Replace with actual ID for the year field
            )
            logger.log("Locate the 'year_input_id' field.", category='INFO')
            year_input.clear()
            logger.log("Clear the year input field.", category='INFO')
            year_input.send_keys(year)
            logger.log(f"Set year to {year}.", category='INFO')

            # Locate Search Button using ID
            search_button = WebDriverWait(self.driver, 60).until(
                EC.element_to_be_clickable((By.XPATH, "//button[@id='adv_search_button']"))
            )
            self.driver.execute_script("arguments[0].click();", search_button)
            logger.log("Clicked the Search Notices button.", category='INFO')

        except TimeoutException as e:
            logger.log("Failed to set search criteria due to timeout.", category='ERROR', exception=e)
            raise
        except Exception as e:
            logger.log("An error occurred while setting search criteria.", category='ERROR', exception=e)
            raise

    def scrape_all_pages(self):
        time.sleep(5)
        """Iterates through pages and scrapes data."""
        page_num = 1
        while True:
            logger.log(f"Scraping page {page_num}.", category='INFO')

            # If no rows are scraped, or if no "Next" button click is successful, stop the loop
            if not self.scrape_tender_table() or not self.click_next_button():
                break
            page_num += 1
            time.sleep(random.uniform(2, 5))

    def parse_row_data(self, cell_text, link_href_text, awarded_supplier, script_name, publication_date=None, contact_info=None):
        """Parses the row data into a dictionary and includes contact information."""

        try:
            script_name = self.script_name
            crawling_date = datetime.now().strftime(EXISTING_DATE_FORMAT)
            crawling_date_obj = datetime.strptime(crawling_date, "%d/%m/%Y")
            formatted_crawling_date = crawling_date_obj.strftime("%Y/%m/%d")
            data = {
                'title': cell_text.split('\n')[0] if cell_text else 'Refer Documents',
                'big_ref_no': re.search(r'Reference No:(\S+)', cell_text).group(1) if re.search(r'Reference No:(\S+)',
                                                                                                cell_text) else None,
                'original_awards_publish_date': contact_info.get(
                    'original_awards_publish_date') if contact_info else publication_date,
                'tender_notice_no': re.search(r'Reference No:(\S+)', cell_text).group(1) if re.search(r'Reference No:(\S+)',
                                                                                               cell_text) else 'Refer Documents',
                'org_name': re.search(r'Published By:(.*)', cell_text).group(1).strip() if re.search(
                    r'Published By:(.*)', cell_text) else 'Refer Documents',
                'regions': 'Northern Europe, Europe',
                'funding_agency': 'Self-Funded',
                'project_location': 'United Kingdom',
                'documents': link_href_text,
                'contractor_details': awarded_supplier if awarded_supplier else 'Refer Documents',
                'script_name': script_name,
                'cpv_codes': contact_info.get('cpv_codes') if contact_info else None,
                'description': contact_info.get('description') if contact_info else 'Refer Documents',
                'awards_published_date': formatted_crawling_date,
                'uid': 'Refer Documents'  # Placeholder, can be set as big_ref_no or another unique value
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
                table = WebDriverWait(self.driver, 60).until(
                    EC.presence_of_element_located((By.XPATH, "//div[@id='dashboard_notices']"))
                )
                rows = table.find_elements(By.XPATH, "//div[@class='search-result']")
                logger.log(f"Found {len(rows)} rows on the page.", category='INFO')

                if not rows:
                    logger.log("No rows found in the results table.", category='WARNING')
                    return False

                for row in rows:
                    print("Check the rows of row:", row)
                    columns = row.find_elements(By.TAG_NAME, "a")

                    # Locate all elements with the class 'search-result-entry' within the row
                    result_entries = row.find_elements(By.XPATH, "//div[@class='search-result-entry']")

                    # Initialize the variable to store the awarded supplier
                    awarded_supplier = None

                    # Loop through each 'search-result-entry' element
                    for entry in result_entries:
                        # Check if the element contains the text 'Awarded supplier'
                        if "Awarded supplier" in entry.text:
                            # Extract the value after 'Awarded supplier'
                            awarded_supplier = entry.text.replace("Awarded supplier", "").strip()
                            break  # Stop searching after finding the match

                    # Print the result
                    if awarded_supplier:
                        print(f"Awarded Supplier: {awarded_supplier}")
                    else:
                        print("Awarded Supplier not found.")

                    if len(columns) < 1:
                        logger.log("Row has fewer columns than expected; skipping row.", category='WARNING')
                        continue

                    link_element_href = columns[0] if columns[0] else None
                    link_href_text = link_element_href.get_attribute("href")

                    cell_data = self.parse_row_data(columns[0].text.strip(), link_href_text, awarded_supplier, self.script_name)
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
            contact_info = {
                'org_address': "Refer Documents",
                'telephone_no': "Refer Documents",
                'email': "Refer Documents",
                'contact_person': "Refer Documents",
                'fax_number': "Refer Documents",
                'org_name': "Refer Documents",
                'description': "Refer Documents"
            }

            # Extract Authority Name
            try:
                # Locate the div with id "home-breadcrumb-description"
                breadcrumb_div = self.driver.find_element(By.XPATH, "//div[@id='home-breadcrumb-description']")

                # Find the h2 tag inside this div
                h2_tag = breadcrumb_div.find_element(By.TAG_NAME, "h2")

                # Extract and print the text of the h2 tag
                breadcrumb_text = h2_tag.text
                print(breadcrumb_text)
                contact_info['org_name'] = breadcrumb_text
            except TimeoutException:
                contact_info['org_name'] = 'Refer Documents'
                logger.log("Authority Name not found; set to None.", category='WARNING')

            # Extract CPV Codes
            try:
                wait = WebDriverWait(self.driver, 10)
                content_block = wait.until(EC.presence_of_element_located((By.XPATH, "//div[@class='content-block']")))

                # Locate the h4 tag with text "Industry"
                industry_header = content_block.find_element(By.XPATH, ".//h4[strong[text()='Industry']]")

                # Find the sibling ul tag and extract li values
                industry_list = industry_header.find_element(By.XPATH, "./following-sibling::ul")
                li_elements = industry_list.find_elements(By.TAG_NAME, "li")

                # Extract text from each li element and use regex to find numeric codes
                codes = []
                for li in li_elements:
                    match = re.search(r'\d{8}', li.text)  # Match 8-digit numeric codes
                    if match:
                        codes.append(match.group())
                cpv_codes = ", ".join(codes)

                print(cpv_codes)  # Outputs: 71322100, 71324000
                contact_info['cpv_codes'] = cpv_codes
            except TimeoutException:
                contact_info['cpv_codes'] = None
                logger.log("CPV Codes not found; set to None.", category='WARNING')

            # Extract Published Date, Estimated Cost, Tender No, Closing Date, UID
            try:
                # Locate the content-block div
                content_block = self.driver.find_element(By.XPATH, "//div[@class='content-block']")

                # Define the target H4 texts to match and their corresponding contact_info keys
                target_h4_map = {
                    "Procurement reference": ["tender_notice_no", "uid"],  # A list for multiple keys
                }

                # Find all <h4> tags within the content-block
                h4_tags = content_block.find_elements(By.TAG_NAME, "h4")

                # Loop through each <h4> tag
                for h4 in h4_tags:
                    # Extract the text inside <strong> for accurate matching
                    h4_text = h4.find_element(By.TAG_NAME, "strong").text.strip()
                    if h4_text in target_h4_map:
                        try:
                            # Locate the sibling <p> tag using XPath
                            sibling_p = h4.find_element(By.XPATH, "following-sibling::p")
                            contact_value = sibling_p.text.strip()

                            # If the target is "Published date", format the date as "YYYY/MM/DD"
                            if h4_text == "Published date":
                                try:
                                    # Parse the date (assuming the format is "23 December 2024")
                                    parsed_date = datetime.strptime(contact_value, "%d %B %Y")
                                    # Format the date to "YYYY/MM/DD"
                                    formatted_date = parsed_date.strftime("%Y/%m/%d")
                                    contact_value = formatted_date
                                except ValueError:
                                    # Handle the case where the date format is unexpected
                                    contact_value = "Invalid date format"

                            # If the target is a list, assign the value to all keys in the list
                            if isinstance(target_h4_map[h4_text], list):
                                for key in target_h4_map[h4_text]:
                                    contact_info[key] = contact_value
                            else:
                                # Assign the value to the single corresponding key
                                contact_info[target_h4_map[h4_text]] = contact_value

                                # Add "United Kingdom" to "project_location" if the key matches
                                if target_h4_map[h4_text] == "project_location":
                                    contact_info[target_h4_map[h4_text]] += ", United Kingdom"
                        except Exception as e:
                            # If <p> tag not found, assign a default value or leave empty
                            if isinstance(target_h4_map[h4_text], list):
                                for key in target_h4_map[h4_text]:
                                    contact_info[key] = "No information available"
                            else:
                                contact_info[target_h4_map[h4_text]] = "No information available"
            except TimeoutException:
                contact_info['tender_notice_no'] = 'Refer Documents'
                contact_info['uid'] = 'Refer Documents'
                logger.log("Estimated Cost not found; set to None.", category='WARNING')

            # Extract Description
            try:
                # Initialize description and address variables
                description_text = None
                formatted_address = None
                # Find content blocks with class name 'content-block'
                content_blocks_desc = self.driver.find_elements(By.XPATH, "//div[@class='content-block']")
                logger.log("Find the content-block")

                # Loop through each content block to find the one with the matching h3 text
                for block in content_blocks_desc:
                    logger.log(f"For loop is working {block}.")
                    # Check if the h3 tag contains the text 'Description'
                    h3 = block.find_element(By.TAG_NAME, 'h3')
                    logger.log("Find the h3 tag", category='INFO')
                    if h3.text == "Description":
                        logger.log(f"Description matches: {h3.text}")
                        # Find the second <p> tag inside this block and extract its text
                        second_p = block.find_elements(By.TAG_NAME, 'p')[1]  # Index 1 for the second <p> tag
                        description_text = second_p.text.replace('\n', ', ').strip()
                        break
                else:
                    logger.log("No 'Description' block found.", category='WARNING')
                # Find all content blocks again for other data extraction
                content_blocks = self.driver.find_elements(By.XPATH, "//div[@class='content-block']")
                # Loop through each content block to find the h4 tag containing specific text
                for block in content_blocks:
                    h4_tags = block.find_elements(By.TAG_NAME, 'h4')
                    for h4 in h4_tags:
                        # Check if the h4 tag contains the text 'Approach to market date'
                        if "Total value of contract" in h4.text:
                            logger.log(f"Found 'Awarded Value' in h4: {h4.text}", category='INFO')
                            # Get the following sibling <p> tag's text
                            p_sibling = h4.find_element(By.XPATH, "following-sibling::p").text
                            formatted_address = p_sibling.strip()
                            break
                else:
                    logger.log("No 'Approach to market date' found.", category='WARNING')
                # Combine description_text and formatted_address
                if description_text and formatted_address:
                    combined_description = f"{description_text} , Awarded Value: {formatted_address}"
                elif description_text:
                    combined_description = description_text
                elif formatted_address:
                    combined_description = f"Approach to market: {formatted_address}"
                else:
                    combined_description = None
                # Assign the combined value to contact_info['description']
                contact_info['description'] = combined_description
                # Log the final combined description
                logger.log(f"Combined Description: {combined_description}", category='INFO')
            except TimeoutException:
                contact_info['description'] = 'Refer Documents'
                logger.log("TimeoutException: Description and Address not found; set to None.", category='WARNING')

            # Extract Original Awards Publish Date
            try:
                # Find all content blocks again for other data extraction
                content_blocks = self.driver.find_elements(By.XPATH, "//div[@class='content-block']")
                # Loop through each content block to find the h4 tag containing specific text
                for block in content_blocks:
                    h4_tags = block.find_elements(By.TAG_NAME, 'h4')
                    for h4 in h4_tags:
                        # Check if the h4 tag contains the text 'Approach to market date'
                        if "Awarded date" in h4.text:
                            logger.log(f"Found 'Awarded date' in h4: {h4.text}", category='INFO')
                            # Get the following sibling <p> tag's text
                            p_sibling = h4.find_element(By.XPATH, "following-sibling::p").text
                            formatted_date = p_sibling.strip()
                            # Convert to desired format
                            date_object = datetime.strptime(formatted_date, "%d %B %Y")  # Convert to datetime object
                            awarded_date = date_object.strftime("%Y/%m/%d")  # Convert to "YYYY/MM/DD"
                            contact_info['original_awards_publish_date'] = awarded_date
                            break
                else:
                    logger.log("Awarded date not found.", category='WARNING')
            except TimeoutException:
                contact_info['original_awards_publish_date'] = 'Refer Documents'
                logger.log("TimeoutException: Description and Address not found; set to None.", category='WARNING')

            # Extract Email, Address, Contact Person, Telephone
            try:
                # Find all content-blocks
                content_blocks = self.driver.find_elements(By.XPATH, "//div[@class='content-block']")

                # Loop through each content block
                for block in content_blocks:
                    # Find the h4 tag inside the content block
                    h4_tags = block.find_elements(By.TAG_NAME, 'h4')

                    for h4 in h4_tags:
                        # Check if the h4 tag contains the text you're looking for
                        if "Address" in h4.text:
                            p_sibling = h4.find_element(By.XPATH, "following-sibling::p").text
                            # Replace newline characters with commas and trim any extra spaces
                            formatted_address = p_sibling.replace("\n", ", ").strip() + ", United Kingdom"
                            print("Address:", formatted_address)
                            org_address = formatted_address
                            contact_info['org_address'] = org_address
                        elif "Telephone" in h4.text:
                            # Get the sibling <p> tag that comes after the h4
                            p_sibling = h4.find_element(By.XPATH, "following-sibling::p")
                            print("Telephone:", p_sibling.text)
                            telephone_text = p_sibling.text
                            contact_info['telephone_no'] = telephone_text
                        elif "Email" in h4.text:
                            # Get the sibling <p> tag that comes after the h4
                            p_sibling = h4.find_element(By.XPATH, "following-sibling::p")
                            print("Email:", p_sibling.text)
                            email = p_sibling.text
                            contact_info['email'] = email
                        elif "Contact name" in h4.text:
                            # Get the sibling <p> tag that comes after the h4
                            p_sibling = h4.find_element(By.XPATH, "following-sibling::p")
                            print("Contact name:", p_sibling.text)
                            contact_person = p_sibling.text
                            contact_info['contact_person'] = contact_person
            except TimeoutException:
                contact_info['org_address'] = "Refer Documents"
                logger.log("Contact Person not found; set to None.", category='WARNING')

            return contact_info

        except Exception as e:
            logger.log("Error scraping contact information.", category='ERROR', exception=e)
            return {}, None  # Return empty contact info and None if an error occurs

    def click_next_button(self):
        """Enhanced method to click the 'Next' button for pagination."""
        retries = 3

        for attempt in range(retries):
            try:
                # Locate the gadget-footer
                try:
                    next_button = self.driver.find_element(By.XPATH, "//div[@class='gadget-footer']")
                except Exception:
                    logger.log("The 'gadget-footer' element is not found; stopping pagination.", category='INFO')
                    return False

                # Try finding the next box
                try:
                    next_box = next_button.find_element(By.XPATH, "//li[@class='standard-paginate-next-box standard-paginate-next-icon']")

                    # Find the <a> tag inside the next box
                    next_button_link = next_box.find_element(By.TAG_NAME, "a")
                    next_button_parent_class = next_button_link.find_element(By.XPATH, "..").get_attribute("class")

                    # Check if the button is disabled
                    if "disabled" in next_button_parent_class:
                        logger.log("The 'Next' button is disabled; stopping pagination.", category='INFO')
                        return False

                    # Scroll into view and click the next button using JavaScript
                    self.driver.execute_script("arguments[0].scrollIntoView(true);", next_button_link)
                    time.sleep(1)
                    self.driver.execute_script("arguments[0].click();", next_button_link)

                    logger.log("Navigated to the next page using JavaScript click.", category='INFO')
                    return True
                except Exception as e:
                    logger.log("Next button not found or is disabled.", category='INFO')
                    return False

            except Exception as e:
                logger.log(f"Error occurred while navigating to the next page: {e}", category='ERROR')
                return False


if __name__ == '__main__':
    try:
        ContractsFinderScraper()
    except Exception as e:
        logger.log("Error while running the main script.", category='ERROR', exception=e)
