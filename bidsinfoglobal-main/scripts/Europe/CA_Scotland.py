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
URL = "https://www.publiccontractsscotland.gov.uk/search/search_mainpage.aspx"
WEB_URL_NAME = "PublicContractsScotland"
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
        self.json_saver = output_json.DataSaver(SCRIPT_NAME, fields=config.TD_FIELDS)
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
        notice_types = ["current", "future"]
        try:
            self.driver = self.setup_driver()
            self.load_page()

            # Wait for page to fully load and check if elements are present
            if not self.wait_for_page_elements():
                logger.log("Page elements not found. Website structure may have changed.", category='CRITICAL')
                return

            # Iterate through each notice type and scrape
            for notice_type in notice_types:
                logger.log(f"Starting scraping for notice type: {notice_type}", category='INFO')

                # Set the search criteria for the current notice type
                if self.set_search_criteria(notice_type=notice_type):
                    # Scrape all pages for the current notice type
                    self.scrape_all_pages()
                    logger.log(f"Completed scraping for notice type: {notice_type}.", category='INFO')
                else:
                    logger.log(f"Failed to set search criteria for notice type: {notice_type}. Skipping.", category='ERROR')

        except Exception as e:
            logger.log("Exception occurred while running the scraper.", category='ERROR', exception=e)
        finally:
            if self.driver:
                self.driver.quit()
            self.json_saver.save_to_json()  # Save all scraped data at the end
            logger.log(f"All data stored as JSON. Scraped {self.total_scraped} tenders.", category='INFO')

    def wait_for_page_elements(self):
        """Wait for critical page elements to ensure the page has loaded properly."""
        try:
            # Wait for the main form to be present
            WebDriverWait(self.driver, 30).until(
                EC.presence_of_element_located((By.TAG_NAME, "form"))
            )
            
            # Check if key elements exist with different possible selectors
            element_selectors = [
                ("ID", "ctl00_maincontent_ddDocType"),
                ("NAME", "ctl00$maincontent$ddDocType"),
                ("XPATH", "//select[contains(@id, 'ddDocType')]"),
            ]
            
            dropdown_found = False
            for selector_type, selector_value in element_selectors:
                try:
                    if selector_type == "ID":
                        element = self.driver.find_element(By.ID, selector_value)
                    elif selector_type == "NAME":
                        element = self.driver.find_element(By.NAME, selector_value)
                    elif selector_type == "XPATH":
                        element = self.driver.find_element(By.XPATH, selector_value)
                    
                    if element:
                        dropdown_found = True
                        logger.log(f"Found dropdown using {selector_type}: {selector_value}", category='INFO')
                        break
                except NoSuchElementException:
                    continue
            
            if not dropdown_found:
                logger.log("Could not find the document type dropdown with any selector.", category='ERROR')
                self.debug_page_structure()
                return False
                
            return True
            
        except TimeoutException:
            logger.log("Page elements did not load within timeout period.", category='ERROR')
            self.debug_page_structure()
            return False

    def debug_page_structure(self):
        """Debug method to log current page structure when elements are not found."""
        try:
            # Log current URL
            logger.log(f"Current URL: {self.driver.current_url}", category='DEBUG')
            
            # Log page title
            logger.log(f"Page title: {self.driver.title}", category='DEBUG')
            
            # Look for any select elements
            select_elements = self.driver.find_elements(By.TAG_NAME, "select")
            logger.log(f"Found {len(select_elements)} select elements on page", category='DEBUG')
            
            for i, select in enumerate(select_elements[:5]):  # Log first 5 select elements
                try:
                    select_id = select.get_attribute("id") or "No ID"
                    select_name = select.get_attribute("name") or "No Name"
                    logger.log(f"Select {i+1}: ID='{select_id}', Name='{select_name}'", category='DEBUG')
                except Exception as e:
                    logger.log(f"Error getting attributes for select element {i+1}: {str(e)}", category='DEBUG')
            
            # Look for input elements with date-related IDs
            date_inputs = self.driver.find_elements(By.XPATH, "//input[contains(@id, 'date') or contains(@id, 'Date')]")
            logger.log(f"Found {len(date_inputs)} date input elements", category='DEBUG')
            
            for i, input_elem in enumerate(date_inputs[:3]):  # Log first 3 date inputs
                try:
                    input_id = input_elem.get_attribute("id") or "No ID"
                    logger.log(f"Date input {i+1}: ID='{input_id}'", category='DEBUG')
                except Exception as e:
                    logger.log(f"Error getting ID for date input {i+1}: {str(e)}", category='DEBUG')
                    
        except Exception as e:
            logger.log(f"Error in debug_page_structure: {str(e)}", category='ERROR')

    def safe_find_element_with_retry(self, by, value, timeout=30, retries=3):
        """Safely find element with retry logic and multiple selector attempts."""
        for attempt in range(retries):
            try:
                element = WebDriverWait(self.driver, timeout).until(
                    EC.presence_of_element_located((by, value))
                )
                return element
            except TimeoutException:
                logger.log(f"Attempt {attempt + 1}: Element not found with {by}='{value}'", category='WARNING')
                if attempt < retries - 1:
                    time.sleep(2)
                    continue
                else:
                    return None
            except Exception as e:
                logger.log(f"Unexpected error finding element: {str(e)}", category='ERROR')
                return None
        return None

    def setup_driver(self):
        """Initializes the Chrome driver in headless mode."""
        try:
            # Add more options for better compatibility
            options_list = [
                '--headless',
                '--no-sandbox',
                '--disable-dev-shm-usage',
                '--disable-gpu',
                '--window-size=1920,1080',
                '--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
            ]
            driver = fn.init_chrome_driver(options_list=options_list)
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
                # Wait a bit for the page to fully render
                time.sleep(5)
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

    def set_search_criteria(self, notice_type="current"):
        """Sets search criteria on the site, including notice type and date range."""
        try:
            notice_type_options = {
                "current": "0",
                "future": "1",
                "contract_results": "2",
                "recent": "3"
            }
            dropdown_value = notice_type_options.get(notice_type.lower(), "0")
            logger.log(f"Setting dropdown value for notice type: {dropdown_value}", category='INFO')

            # Try multiple selectors for the dropdown
            dropdown_selectors = [
                (By.ID, "ctl00_maincontent_ddDocType"),
                (By.NAME, "ctl00$maincontent$ddDocType"),
                (By.XPATH, "//select[contains(@id, 'ddDocType')]"),
                (By.XPATH, "//select[contains(@name, 'ddDocType')]")
            ]
            
            dropdown = None
            for by, selector in dropdown_selectors:
                dropdown = self.safe_find_element_with_retry(by, selector, timeout=20, retries=2)
                if dropdown:
                    logger.log(f"Found dropdown using selector: {by}='{selector}'", category='INFO')
                    break
            
            if not dropdown:
                logger.log("Could not find document type dropdown with any selector", category='ERROR')
                return False

            select = Select(dropdown)
            select.select_by_value(dropdown_value)
            logger.log(f"Selected notice type: {select.first_selected_option.text}", category='INFO')

            # Try multiple selectors for date inputs
            from_date_selectors = [
                (By.ID, "ctl00_maincontent_dtFromDate_dateInput"),
                (By.NAME, "ctl00$maincontent$dtFromDate$dateInput"),
                (By.XPATH, "//input[contains(@id, 'dtFromDate')]"),
            ]
            
            from_date_input = None
            for by, selector in from_date_selectors:
                from_date_input = self.safe_find_element_with_retry(by, selector, timeout=20, retries=2)
                if from_date_input:
                    logger.log(f"Found from date input using: {by}='{selector}'", category='INFO')
                    break
            
            if not from_date_input:
                logger.log("Could not find 'From Date' input field", category='ERROR')
                return False

            from_date_input.clear()
            from_date_input.send_keys(self.published_from_date)
            logger.log(f"Set 'Published From' date to {self.published_from_date}.", category='INFO')

            to_date_selectors = [
                (By.ID, "ctl00_maincontent_dtToDate_dateInput"),
                (By.NAME, "ctl00$maincontent$dtToDate$dateInput"),
                (By.XPATH, "//input[contains(@id, 'dtToDate')]"),
            ]
            
            to_date_input = None
            for by, selector in to_date_selectors:
                to_date_input = self.safe_find_element_with_retry(by, selector, timeout=20, retries=2)
                if to_date_input:
                    logger.log(f"Found to date input using: {by}='{selector}'", category='INFO')
                    break
            
            if not to_date_input:
                logger.log("Could not find 'To Date' input field", category='ERROR')
                return False

            to_date_input.clear()
            to_date_input.send_keys(self.published_to_date)
            logger.log(f"Set 'Published To' date to {self.published_to_date}.", category='INFO')

            # Try multiple selectors for search button
            search_button_selectors = [
                (By.ID, "ctl00_maincontent_btnSearch"),
                (By.NAME, "ctl00$maincontent$btnSearch"),
                (By.XPATH, "//input[@type='submit' and contains(@id, 'btnSearch')]"),
                (By.XPATH, "//input[@value='Search Notices']"),
            ]
            
            search_button = None
            for by, selector in search_button_selectors:
                search_button = self.safe_find_element_with_retry(by, selector, timeout=20, retries=2)
                if search_button:
                    logger.log(f"Found search button using: {by}='{selector}'", category='INFO')
                    break
            
            if not search_button:
                logger.log("Could not find search button", category='ERROR')
                return False

            # Wait for button to be clickable
            WebDriverWait(self.driver, 30).until(
                EC.element_to_be_clickable(search_button)
            )
            
            self.driver.execute_script("arguments[0].click();", search_button)
            logger.log("Clicked the Search Notices button.", category='INFO')

            # Wait for search results to load with increased timeout
            try:
                WebDriverWait(self.driver, 120).until(
                    EC.invisibility_of_element_located((By.CLASS_NAME, "pcs-updateprogress"))
                )
                logger.log("Search executed and results loaded.", category='INFO')
            except TimeoutException:
                # Sometimes the progress indicator doesn't appear, so check for results directly
                logger.log("Progress indicator timeout, checking for results directly...", category='WARNING')
                time.sleep(10)  # Give it some more time
                
            return True
            
        except TimeoutException as e:
            logger.log("Failed to set search criteria due to timeout.", category='ERROR', exception=e)
            return False
        except Exception as e:
            logger.log("An error occurred while setting search criteria.", category='ERROR', exception=e)
            return False

    def scrape_all_pages(self):
        """Iterates through pages and scrapes data."""
        time.sleep(15)  # Initial wait for results to load
        page_num = 1
        
        while True:
            logger.log(f"Scraping page {page_num}.", category='INFO')

            # If no rows are scraped, or if no "Next" button click is successful, stop the loop
            if not self.scrape_tender_table() or not self.click_next_button():
                break
            page_num += 1
            time.sleep(random.uniform(2, 5))

    def parse_row_data(self, cell_text, link_text, script_name, publication_date=None, contact_info=None):
        """Parses the row data into a dictionary and includes contact information."""
        try:
            script_name = self.script_name
            crawling_date = datetime.now().strftime(EXISTING_DATE_FORMAT)
            crawling_date_obj = datetime.strptime(crawling_date, "%d/%m/%Y")
            formatted_crawling_date = crawling_date_obj.strftime("%Y/%m/%d")
            
            data = {
                'tender_title': cell_text.split('\n')[0] if cell_text else None,
                'original_published_date': contact_info.get('original_published_date') if contact_info else publication_date,
                'big_ref_no': contact_info.get('original_published') if contact_info else None,
                'tender_type': 'Live',
                'tender_no': re.search(r'Reference No:(\S+)', cell_text).group(1) if re.search(r'Reference No:(\S+)', cell_text) else None,
                'authority_name': re.search(r'Published By:(.*)', cell_text).group(1).strip() if re.search(r'Published By:(.*)', cell_text) else None,
                'tender_competition': "Not-Specified",
                'country': 'Scotland, United Kingdom',
                'regions': 'Northern Europe, Europe',
                'funding_agency': 'Self-Funded',
                'emd': contact_info.get('emd') if contact_info else 'Refer Documents',
                'closing_date': contact_info.get('closing_date') if contact_info else None,
                'estimated_cost': contact_info.get('estimated_cost') if contact_info else 'Refer Documents',
                'documents': link_text,
                'script_name': script_name,
                'cpv_codes': contact_info.get('cpv_codes') if contact_info else None,
                'description': contact_info.get('description') if contact_info else None,
                'published_date': formatted_crawling_date,
                'uid': re.search(r'Reference No:(\S+)', cell_text).group(1) if re.search(r'Reference No:(\S+)', cell_text) else None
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
        time.sleep(15)
        retries = 3
        
        for attempt in range(retries):
            try:
                # Try multiple selectors for the table
                table_selectors = [
                    (By.ID, "maintablecontent"),
                    (By.XPATH, "//table[contains(@id, 'maintable')]"),
                    (By.XPATH, "//div[contains(@class, 'pcs-tbl')]"),
                ]
                
                table = None
                for by, selector in table_selectors:
                    table = self.safe_find_element_with_retry(by, selector, timeout=30, retries=2)
                    if table:
                        logger.log(f"Found table using: {by}='{selector}'", category='INFO')
                        break
                
                if not table:
                    logger.log("Could not find results table with any selector", category='ERROR')
                    return False

                rows = table.find_elements(By.CSS_SELECTOR, ".pcs-tbl-row, .pcs-tbl-altrow")
                logger.log(f"Found {len(rows)} rows on the page.", category='INFO')

                if not rows:
                    logger.log("No rows found in the results table.", category='WARNING')
                    return False

                for row in rows:
                    try:
                        columns = row.find_elements(By.TAG_NAME, "td")
                        if len(columns) < 2:
                            logger.log("Row has fewer columns than expected; skipping row.", category='WARNING')
                            continue

                        link_tag = columns[1].find_element(By.TAG_NAME, "a") if columns[1].find_elements(By.TAG_NAME, "a") else None
                        link_text = link_tag.get_attribute("href") if link_tag else None

                        cell_data = self.parse_row_data(columns[1].text.strip(), link_text, self.script_name)
                        logger.log(f"Parsed row data: {cell_data}", category='DEBUG')

                        if link_tag and link_text:
                            logger.log(f"Found link in second column with href: {link_text}", category='DEBUG')

                            # Attempt to open link and extract info
                            try:
                                self.driver.execute_script(f"window.open('{link_text}', '_blank');")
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
                            except Exception as detail_error:
                                logger.log(f"Error extracting details from link: {str(detail_error)}", category='WARNING')
                                # Close any open windows and switch back
                                if len(self.driver.window_handles) > 1:
                                    self.driver.close()
                                    self.driver.switch_to.window(self.driver.window_handles[0])

                        if cell_data:
                            self.json_saver.update_ca(cell_data)
                            self.total_scraped += 1
                    except StaleElementReferenceException:
                        logger.log("StaleElementReferenceException encountered in row processing, continuing to next row.", category='WARNING')
                        continue

                return True
                
            except StaleElementReferenceException as e:
                logger.log("Error scraping tender table due to stale element. Retrying...", category='ERROR', exception=e)
                time.sleep(1)  # Optional delay before retrying
            except Exception as e:
                logger.log("Error scraping tender table.", category='ERROR', exception=e)
                return False

        return False  # Return False if all attempts fail

    def extract_contact_info(self):
        """Extracts tender details from the page after navigating to link_href."""
        try:
            contact_info = {}

            # Click on the 'Full Notice Text' tab (Tab2)
            tab2_selectors = [
                (By.ID, "Tab2"),
                (By.XPATH, "//a[contains(@id, 'Tab2')]"),
                (By.XPATH, "//a[contains(text(), 'Full Notice')]"),
            ]
            
            tab2_element = None
            for by, selector in tab2_selectors:
                tab2_element = self.safe_find_element_with_retry(by, selector, timeout=30, retries=2)
                if tab2_element:
                    break
            
            if not tab2_element:
                logger.log("Could not find Tab2 button, trying to extract from current page", category='WARNING')
            else:
                tab2_element.click()
                logger.log('Clicked on the Tab2 button.', category='INFO')

                # Wait for the tab to load
                WebDriverWait(self.driver, 60).until(
                    EC.presence_of_element_located(
                        (By.ID, "ctl00_ContentPlaceHolder1_tab_StandardNoticeView1_Page2"))
                )
                logger.log('Page loaded, target div is visible.', category='INFO')

            # Extract estimated cost if available
            try:
                h4_element = WebDriverWait(self.driver, 30).until(
                    EC.presence_of_element_located(
                        (By.XPATH, "//h4[normalize-space(text())='II.1.5) Estimated total value']")
                    )
                )
                p_element_estimated = h4_element.find_element(By.XPATH, "following-sibling::p")
                span_elements = p_element_estimated.find_elements(By.XPATH, ".//span")
                contact_info['estimated_cost'] = f"{span_elements[0].text.strip()} {span_elements[1].text.strip()}" if len(span_elements) > 1 else None
            except TimeoutException:
                try:
                    # Alternative extraction method
                    container = self.driver.find_element(By.ID, "ctl00_ContentPlaceHolder1_tab_StandardNoticeView1_Page2")
                    logger.log("Located the container with ID: ctl00_ContentPlaceHolder1_tab_StandardNoticeView1_Page2", category='INFO')

                    h3_element = WebDriverWait(container, 10).until(
                        EC.presence_of_element_located(
                            (By.XPATH, ".//h3[text()='Value of the contract']")
                        )
                    )
                    logger.log("Located the <h3> tag with text 'Value of the contract'", category='INFO')

                    p_element = h3_element.find_element(By.XPATH, "following-sibling::p")
                    cpv_code_except = p_element.text
                    logger.log(f"Extracted text from sibling <p>: {cpv_code_except}", category='INFO')
                    
                    # Extract using regex and rearrange
                    match = re.search(r"Currency:\s*(\w+)\s*Price:\s*([\d.]+)", cpv_code_except)
                    if match:
                        currency = match.group(1)
                        price = match.group(2)
                        cpv_code = f"{price} {currency}"
                        logger.log(f"Formatted output: {cpv_code}", category='INFO')
                        contact_info['estimated_cost'] = cpv_code
                except TimeoutException:
                    contact_info['estimated_cost'] = None
                    logger.log("Estimated Cost not found; set to None.", category='INFO')

            # Extract CPV code
            try:
                h4_element = WebDriverWait(self.driver, 30).until(
                    EC.presence_of_element_located(
                        (By.XPATH, "//h4[normalize-space(text())='II.1.2) Main CPV code']")
                    )
                )
                p_element_cpv = h4_element.find_element(By.XPATH, "following-sibling::p")
                contact_info['cpv_codes'] = p_element_cpv.text.strip()
            except TimeoutException:
                try:
                    # Alternative method
                    container = self.driver.find_element(By.ID, "ctl00_ContentPlaceHolder1_tab_StandardNoticeView1_Page5")
                    logger.log(f"Locate the page 5 id", category='INFO')

                    grid_item_row = container.find_element(By.XPATH, ".//tr[@class='GridItem']")
                    logger.log(f"find the element of GridItem class..", category='INFO')

                    th_element = grid_item_row.find_element(By.TAG_NAME, "th")
                    logger.log(f"Find the element of the th tag inside the GridItem", category='INFO')

                    th_value = self.driver.execute_script("return arguments[0].textContent;", th_element).strip()
                    logger.log(f"Extracted value from <th>: {th_value}", category='INFO')
                    contact_info['cpv_codes'] = th_value
                except TimeoutException:
                    contact_info['cpv_codes'] = None
                    logger.log("CPV codes not found; set to None.", category='INFO')

            # Extract description
            try:
                total_value = None
                estimated_total = None
                
                try:
                    h4_element = WebDriverWait(self.driver, 30).until(
                        EC.presence_of_element_located(
                            (By.XPATH, "//h4[normalize-space(text())='II.1.7) Total value of the procurement']")
                        )
                    )
                    total_value = h4_element.find_element(By.XPATH, "following-sibling::p").text.strip()
                except TimeoutException:
                    logger.log("Total value not found.", category='INFO')
                
                try:
                    h4_element_total = WebDriverWait(self.driver, 30).until(
                        EC.presence_of_element_located(
                            (By.XPATH, "//h4[normalize-space(text())='II.1.5) Estimated total value']")
                        )
                    )
                    estimated_total = h4_element_total.find_element(By.XPATH, "following-sibling::p").text.strip()
                    logger.log(f"Extract the estimated Total: {estimated_total}", category='INFO')
                except TimeoutException:
                    logger.log("Estimated total not found.", category='INFO')
                
                try:
                    h4_element = WebDriverWait(self.driver, 30).until(
                        EC.presence_of_element_located(
                            (By.XPATH, "//h4[normalize-space(text())='II.2.4) Description of the procurement']")
                        )
                    )
                    # Locate all sibling <p> elements until the next <h4>
                    description_paragraphs = h4_element.find_elements(By.XPATH,
                                                                      "following-sibling::p[preceding-sibling::h4[normalize-space(text())='II.2.4) Description of the procurement'] and not(preceding-sibling::h4[normalize-space(text())='II.2.5) Award criteria'])]")
                    # Extract and combine text from the selected <p> elements
                    description = ' '.join([p.text.strip() for p in description_paragraphs])
                    if total_value or estimated_total:
                        additional_info = ", ".join(
                            str(value) for value in [total_value, estimated_total] if value
                        )
                        description = f"{description}, {additional_info}"
                    contact_info['description'] = description
                except TimeoutException:
                    contact_info['description'] = None
            except TimeoutException:
                try:
                    # Alternative method
                    container = self.driver.find_element(By.ID, "ctl00_ContentPlaceHolder1_tab_StandardNoticeView1_Page2")
                    logger.log("Located the container with ID: ctl00_ContentPlaceHolder1_tab_StandardNoticeView1_Page2", category='INFO')

                    h3_element = WebDriverWait(container, 10).until(
                        EC.presence_of_element_located(
                            (By.XPATH, ".//h3[text()='Short Contract Description']")
                        )
                    )
                    logger.log("Located the <h3> tag with text 'Short Contract Description'", category='INFO')

                    p_element = h3_element.find_element(By.XPATH, "following-sibling::p")
                    logger.log(f"Find the element of sibling of p tag", category='INFO')
                    description_except = p_element.text
                    logger.log(f"Extracted text from sibling <p>: {description_except}", category='INFO')
                    contact_info['description'] = description_except
                except TimeoutException:
                    contact_info['description'] = None
                    logger.log("Description not found; set to None.", category='INFO')

            # Extract Original Published Date
            try:
                h3_element = WebDriverWait(self.driver, 30).until(
                    EC.presence_of_element_located(
                        (By.XPATH, "//h3[normalize-space(text())='VI.5) Date of dispatch of this notice']")
                    )
                )
                logger.log("xpath of '//h3[normalize-space(text())='VI.5) Date of dispatch of this notice']//p' found.", category='INFO')

                published_date_text = h3_element.find_element(By.XPATH, "following-sibling::p").text.strip()
                published_date = datetime.strptime(published_date_text, "%d/%m/%Y")
                contact_info['original_published_date'] = published_date.strftime("%Y/%m/%d")
            except TimeoutException:
                contact_info['original_published_date'] = None
                logger.log("Original Published Date not found; set to None.", category='INFO')

            # Extract deadline date
            try:
                deadline_selectors = [
                    (By.ID, "ctl00_ContentPlaceHolder1_tab_StandardNoticeView1_notice_introduction1_lblDeadlineDate"),
                    (By.XPATH, "//span[contains(@id, 'lblDeadlineDate')]"),
                    (By.XPATH, "//label[contains(text(), 'Deadline')]/following-sibling::span"),
                ]
                
                deadline_date_element = None
                for by, selector in deadline_selectors:
                    deadline_date_element = self.safe_find_element_with_retry(by, selector, timeout=30, retries=2)
                    if deadline_date_element:
                        break
                
                if deadline_date_element:
                    deadline_date = deadline_date_element.text.strip()

                    # Attempt to parse and format the date if it's not empty
                    if deadline_date:
                        try:
                            deadline_date_obj = datetime.strptime(deadline_date, "%d/%m/%Y")
                            contact_info['closing_date'] = deadline_date_obj.strftime("%Y/%m/%d")
                            logger.log(f"Deadline Date: {contact_info['closing_date']}", category='INFO')
                        except ValueError:
                            contact_info['closing_date'] = None
                            logger.log(f"Invalid date format: '{deadline_date}'. Set closing_date to None.", category='WARNING')
                    else:
                        # If the deadline date is empty, calculate the date 6 months after the publication date
                        if 'original_published_date' in contact_info and contact_info['original_published_date']:
                            published_date = datetime.strptime(contact_info['original_published_date'], "%Y/%m/%d")
                            six_months_later = published_date + timedelta(days=180)
                            contact_info['closing_date'] = six_months_later.strftime("%Y/%m/%d")
                            logger.log(f"Deadline Date is empty; set to 6 months after publication date: {contact_info['closing_date']}", category='INFO')
                        else:
                            contact_info['closing_date'] = None
                            logger.log("Deadline Date text is empty and no publication date available; set to None.", category='WARNING')
                else:
                    contact_info['closing_date'] = None
                    logger.log("Deadline Date element not found; set to None.", category='WARNING')
            except TimeoutException:
                contact_info['closing_date'] = None
                logger.log("Deadline Date element not found; set to None.", category='WARNING')

            # Extract contact details and address
            try:
                address = []
                h3_element = WebDriverWait(self.driver, 30).until(
                    EC.presence_of_element_located(
                        (By.XPATH, "//h3[normalize-space(text())='I.1) Name and addresses']")
                    )
                )
                div_element = h3_element.find_element(By.XPATH, "following-sibling::div")
                p_elements = div_element.find_elements(By.XPATH, ".//p")

                for i, p in enumerate(p_elements):
                    p_text = p.text.strip()

                    if i < 5:
                        address.append(p_text)
                    else:
                        if "Contact person" in p_text:
                            contact_info['contact_person'] = p_text.replace('Contact person: ', '').strip()
                        elif "Telephone" in p_text:
                            contact_info['telephone'] = p_text.replace('Telephone: ', '').strip()
                        elif "E-mail" in p_text:
                            contact_info['email'] = p_text.replace('E-mail: ', '').strip()
                        elif "Fax" in p_text:
                            contact_info['fax_number'] = p_text.replace('Fax: ', '').strip()

                contact_info['address'] = ', '.join(address)
                logger.log(f"Extracted contact info: {contact_info}", category='INFO')
            except Exception as e:
                try:
                    # Alternative method
                    container = self.driver.find_element(By.ID, "ctl00_ContentPlaceHolder1_tab_StandardNoticeView1_Page2")
                    logger.log("Located the container with ID 'ctl00_ContentPlaceHolder1_tab_StandardNoticeView1_Page2'", category='INFO')

                    target_tr = container.find_element(
                        By.XPATH,
                        ".//tr[td/h3[text()='Official Name and Address of the Contracting Authority/Entity']]"
                    )
                    logger.log("Located the <tr> with the matching h3 text.", category='INFO')

                    sibling_tr = target_tr.find_element(By.XPATH, "following-sibling::tr")
                    logger.log("Located the sibling <tr> of the matching <tr>.", category='INFO')

                    span_elements = sibling_tr.find_elements(By.TAG_NAME, "span")
                    logger.log(f"Found {len(span_elements)} <span> elements in the sibling <tr>.", category='INFO')

                    span_texts = [span.text.strip() for span in span_elements if span.text.strip()]
                    logger.log(f"Extracted span texts: {span_texts}", category='INFO')

                    # Store the first six <span> values as 'address'
                    address = " ".join(span_texts[:6])
                    logger.log(f"Address: {address}", category='INFO')

                    # Store the remaining details in separate variables
                    contact_no = span_texts[7] if len(span_texts) > 7 else None
                    fax = span_texts[8] if len(span_texts) > 8 else None
                    email = span_texts[9] if len(span_texts) > 9 else None
                    contact_info['address'] = address
                    contact_info['telephone'] = contact_no
                    contact_info['fax_number'] = fax
                    contact_info['email'] = email
                except Exception as e:
                    logger.log(f"Error while extracting contact details: {str(e)}", category='ERROR')

            return contact_info
        except Exception as e:
            logger.log("Error scraping contact information.", category='ERROR', exception=e)
            return {}  # Return empty contact info if an error occurs

    def click_next_button(self):
        """Enhanced method to click the 'Next' button for pagination."""
        retries = 3
        wait_time = 30

        for attempt in range(retries):
            try:
                WebDriverWait(self.driver, wait_time).until(
                    EC.invisibility_of_element_located((By.CLASS_NAME, "pcs-updateprogress"))
                )
                logger.log("Attempting to locate 'Next' button.", category='DEBUG')

                # Try multiple selectors for the Next button
                next_button_selectors = [
                    (By.ID, "ctl00_maincontent_PagingHelperBottom_btnNext"),
                    (By.XPATH, "//input[@value='Next' or @value='next']"),
                    (By.XPATH, "//a[contains(text(), 'Next')]"),
                    (By.XPATH, "//input[contains(@id, 'btnNext')]"),
                ]
                
                next_button = None
                for by, selector in next_button_selectors:
                    next_button = self.safe_find_element_with_retry(by, selector, timeout=10, retries=1)
                    if next_button:
                        logger.log(f"Found Next button using: {by}='{selector}'", category='INFO')
                        break
                
                if not next_button:
                    logger.log("Could not find Next button with any selector.", category='INFO')
                    return False

                # Check if button is disabled
                next_button_parent_class = next_button.find_element(By.XPATH, "..").get_attribute("class")
                if "disabled" in next_button_parent_class or next_button.get_attribute("disabled"):
                    logger.log("The 'Next' button is disabled; stopping pagination.", category='INFO')
                    return False

                self.driver.execute_script("arguments[0].scrollIntoView(true);", next_button)
                time.sleep(1)
                self.driver.execute_script("arguments[0].click();", next_button)

                logger.log("Navigated to the next page using JavaScript click.", category='INFO')
                return True
                
            except (ElementClickInterceptedException, TimeoutException) as e:
                logger.log(f"Error clicking 'Next' button (attempt {attempt + 1}/{retries}): {str(e)}", category='ERROR')
                time.sleep(2)

        logger.log("Failed to click 'Next' button after multiple attempts.", category='ERROR')
        return False


if __name__ == '__main__':
    try:
        PublicContractsScotlandScraper()
    except Exception as e:
        logger.log("Error while running the main script.", category='ERROR', exception=e)