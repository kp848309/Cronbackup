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
WEB_URL_NAME = "scotland_uk"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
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

            # Iterate through each notice type and scrape
            for notice_type in notice_types:
                logger.log(f"Starting scraping for notice type: {notice_type}", category='INFO')

                # Set the search criteria for the current notice type
                self.set_search_criteria(notice_type=notice_type)

                # Scrape all pages for the current notice type
                self.scrape_all_pages()

                # Log completion for the current notice type
                logger.log(f"Completed scraping for notice type: {notice_type}.", category='INFO')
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

            dropdown = WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.ID, "ctl00_maincontent_ddDocType"))
            )
            select = Select(dropdown)
            select.select_by_value(dropdown_value)
            logger.log(f"Selected notice type: {select.first_selected_option.text}", category='INFO')

            from_date_input = WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.ID, "ctl00_maincontent_dtFromDate_dateInput"))
            )
            from_date_input.clear()
            from_date_input.send_keys(self.published_from_date)
            logger.log(f"Set 'Published From' date to {self.published_from_date}.", category='INFO')

            to_date_input = WebDriverWait(self.driver, 60).until(
                EC.presence_of_element_located((By.ID, "ctl00_maincontent_dtToDate_dateInput"))
            )
            to_date_input.clear()
            to_date_input.send_keys(self.published_to_date)
            logger.log(f"Set 'Published To' date to {self.published_to_date}.", category='INFO')

            # Locate Search Button using ID
            search_button = WebDriverWait(self.driver, 60).until(
                EC.element_to_be_clickable((By.ID, "ctl00_maincontent_btnSearch"))
            )
            self.driver.execute_script("arguments[0].click();", search_button)
            logger.log("Clicked the Search Notices button.", category='INFO')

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

    def parse_row_data(self, cell_text, link_text, script_name, publication_date=None, contact_info=None):
        """Parses the row data into a dictionary and includes contact information."""

        try:
            script_name = self.script_name
            crawling_date = datetime.now().strftime(EXISTING_DATE_FORMAT)
            crawling_date_obj = datetime.strptime(crawling_date, "%d/%m/%Y")
            formatted_crawling_date = crawling_date_obj.strftime("%Y/%m/%d")
            data = {
                'tender_title': cell_text.split('\n')[0] if cell_text else None,
                'original_published_date': contact_info.get(
                    'original_published_date') if contact_info else publication_date,
                'big_ref_no': contact_info.get(
                    'original_published') if contact_info else None,
                'tender_type': 'Live',
                'tender_no': re.search(r'Reference No:(\S+)', cell_text).group(1) if re.search(r'Reference No:(\S+)',
                                                                                               cell_text) else None,
                'authority_name': re.search(r'Published By:(.*)', cell_text).group(1).strip() if re.search(
                    r'Published By:(.*)', cell_text) else None,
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
                'uid': re.search(r'Reference No:(\S+)', cell_text).group(1) if re.search(r'Reference No:(\S+)',
                                                                                         cell_text) else None
                # Placeholder, can be set as big_ref_no or another unique value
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
        time.sleep(15)
        """Scrapes the tender table rows from the current page."""
        retries = 3
        for attempt in range(retries):
            try:
                table = WebDriverWait(self.driver, 60).until(
                    EC.presence_of_element_located((By.ID, "maintablecontent"))
                )
                rows = table.find_elements(By.CSS_SELECTOR, ".pcs-tbl-row, .pcs-tbl-altrow")
                logger.log(f"Found {len(rows)} rows on the page.", category='INFO')

                if not rows:
                    logger.log("No rows found in the results table.", category='WARNING')
                    return False

                for row in rows:
                    print("Check the rows of row:", row)
                    columns = row.find_elements(By.TAG_NAME, "td")
                    if len(columns) < 2:
                        logger.log("Row has fewer columns than expected; skipping row.", category='WARNING')
                        continue

                    link_tag = columns[1].find_element(By.TAG_NAME, "a") if columns[1].find_elements(By.TAG_NAME,
                                                                                                     "a") else None
                    link_text = link_tag.get_attribute("href")

                    cell_data = self.parse_row_data(columns[1].text.strip(), link_text, self.script_name)
                    logger.log(f"Parsed row data: {cell_data}", category='DEBUG')

                    link_element = columns[1].find_element(By.TAG_NAME, "a") if columns[1].find_elements(By.TAG_NAME,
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

            # Click on the 'Full Notice Text' tab (Tab2)
            tab2_element = WebDriverWait(self.driver, 60).until(
                EC.element_to_be_clickable((By.ID, "Tab2"))
            )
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
                contact_info[
                    'estimated_cost'] = f"{span_elements[0].text.strip()} {span_elements[1].text.strip()}" if len(
                    span_elements) > 1 else None
            except TimeoutException:
                try:
                    # Locate the container
                    container = self.driver.find_element(By.ID,
                                                         "ctl00_ContentPlaceHolder1_tab_StandardNoticeView1_Page2")
                    logger.log("Located the container with ID: ctl00_ContentPlaceHolder1_tab_StandardNoticeView1_Page2",
                               category='INFO')

                    # Wait for the specific <h3> tag with text "Short Contract Description"
                    h3_element = WebDriverWait(container, 10).until(
                        EC.presence_of_element_located(
                            (By.XPATH, ".//h3[text()='Value of the contract']")
                        )
                    )
                    logger.log("Located the <h3> tag with text 'Short Contract Description'", category='INFO')

                    # Find the sibling <p> tag
                    p_element = h3_element.find_element(By.XPATH, "following-sibling::p")
                    logger.log(f"Find the element of sibling of p tag", category='INFO')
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
                    # Locate the container with the specified ID
                    container = self.driver.find_element(By.ID,
                                                         "ctl00_ContentPlaceHolder1_tab_StandardNoticeView1_Page5")
                    logger.log(f"Locate the page 5 id", category='INFO')

                    # Find the single 'tr' with class 'GridItem' within the specified container
                    grid_item_row = container.find_element(By.XPATH, ".//tr[@class='GridItem']")
                    logger.log(f"find the element of GridItem class..", category='INFO')

                    # Get the single 'th' element within the row
                    th_element = grid_item_row.find_element(By.TAG_NAME, "th")
                    logger.log(f"Find the element of the th tag inside the GridItem", category='INFO')

                    # Extract the text using JavaScript as a fallback
                    th_value = self.driver.execute_script("return arguments[0].textContent;", th_element).strip()
                    logger.log(f"Extracted value from <th>: {th_value}", category='INFO')
                    contact_info['cpv_codes'] = th_value
                except TimeoutException:
                    contact_info['cpv_codes'] = None
                    logger.log("Estimated Cost not found; set to None.", category='INFO')

            # Extract description
            try:
                # Initialize total_value to None to avoid UnboundLocalError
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
                    logger.log("Description not found; set to None.", category='INFO')
                try:
                    h4_element_total = WebDriverWait(self.driver, 30).until(
                        EC.presence_of_element_located(
                            (By.XPATH, "//h4[normalize-space(text())='II.1.5) Estimated total value']")
                        )
                    )
                    estimated_total = h4_element_total.find_element(By.XPATH, "following-sibling::p").text.strip()
                    logger.log(f"Extrac the estimated Total: {estimated_total}", category='INFO')
                except TimeoutException:
                    logger.log("Description not found; set to None.", category='INFO')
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
                    # Locate the container
                    container = self.driver.find_element(By.ID,
                                                         "ctl00_ContentPlaceHolder1_tab_StandardNoticeView1_Page2")
                    logger.log("Located the container with ID: ctl00_ContentPlaceHolder1_tab_StandardNoticeView1_Page2",
                               category='INFO')

                    # Wait for the specific <h3> tag with text "Short Contract Description"
                    h3_element = WebDriverWait(container, 10).until(
                        EC.presence_of_element_located(
                            (By.XPATH, ".//h3[text()='Short Contract Description']")
                        )
                    )
                    logger.log("Located the <h3> tag with text 'Short Contract Description'", category='INFO')

                    # Find the sibling <p> tag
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
                logger.log(
                    "xpath of '//h3[normalize-space(text())='VI.5) Date of dispatch of this notice']//p' found.",
                    category='INFO')

                # Find the sibling <p> tag
                published_date_text = h3_element.find_element(By.XPATH, "following-sibling::p").text.strip()
                # Convert to datetime object
                published_date = datetime.strptime(published_date_text, "%d/%m/%Y")
                contact_info['original_published_date'] = published_date.strftime("%Y/%m/%d")
            except TimeoutException:
                contact_info['original_published_date'] = None
                logger.log("Original Published Date not found; set to None.", category='INFO')

            # Extract deadline date
            try:
                deadline_date_element = WebDriverWait(self.driver, timeout=60).until(
                    EC.presence_of_element_located((By.XPATH,
                                                    "//span[@id='ctl00_ContentPlaceHolder1_tab_StandardNoticeView1_notice_introduction1_lblDeadlineDate']"))
                )
                deadline_date = self.driver.execute_script("return arguments[0].textContent;", deadline_date_element).strip()
                logger.log(f"Check the deadline date: {deadline_date}", category='INFO')

                # Attempt to parse and format the date if it's not empty
                if deadline_date:
                    try:
                        # Convert to datetime object
                        deadline_date_obj = datetime.strptime(deadline_date, "%d/%m/%Y")

                        # Format the date in "YYYY/MM/DD"
                        contact_info['closing_date'] = deadline_date_obj.strftime("%Y/%m/%d")
                        logger.log(f"Deadline Date: {contact_info['closing_date']}", category='INFO')
                    except ValueError:
                        # Handle invalid date format
                        contact_info['closing_date'] = None
                        logger.log(f"Invalid date format: '{deadline_date}'. Set closing_date to None.",
                                   category='WARNING')
                else:
                    # Handle empty date
                    # contact_info['closing_date'] = None
                    logger.log("Deadline Date text is empty; set to None.", category='WARNING')
                    # If the deadline date is empty, calculate the date 6 months after the publication date
                    six_months_later = published_date + timedelta(days=180)  # Approximate 6 months
                    print("Check the six months later:", six_months_later)
                    contact_info['closing_date'] = six_months_later.strftime("%Y/%m/%d")
                    logger.log(
                        f"Deadline Date is empty; set to 6 months after publication date: {contact_info['closing_date']}",
                        category='INFO')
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
                        p_text = p.text.strip()  # Get and clean the text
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
                    # Locate the container by ID
                    container = self.driver.find_element(By.ID,
                                                         "ctl00_ContentPlaceHolder1_tab_StandardNoticeView1_Page2")
                    logger.log(
                        "Located the container with ID 'ctl00_ContentPlaceHolder1_tab_StandardNoticeView1_Page2'",
                        category='INFO')

                    # Locate the <tr> containing the specific h3 text
                    target_tr = container.find_element(
                        By.XPATH,
                        ".//tr[td/h3[text()='Official Name and Address of the Contracting Authority/Entity']]"
                    )
                    logger.log("Located the <tr> with the matching h3 text.", category='INFO')

                    # Locate the sibling <tr> of the matched <tr>
                    sibling_tr = target_tr.find_element(By.XPATH, "following-sibling::tr")
                    logger.log("Located the sibling <tr> of the matching <tr>.", category='INFO')

                    # Extract all <span> elements within the sibling <tr>
                    span_elements = sibling_tr.find_elements(By.TAG_NAME, "span")
                    logger.log(f"Found {len(span_elements)} <span> elements in the sibling <tr>.", category='INFO')

                    # Extract text from the <span> elements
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
            return {}, None  # Return empty contact info and None if an error occurs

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

                next_button = self.driver.find_element(By.ID, "ctl00_maincontent_PagingHelperBottom_btnNext")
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
        PublicContractsScotlandScraper()
    except Exception as e:
        logger.log("Error while running the main script.", category='ERROR', exception=e)

