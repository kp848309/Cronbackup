import time
import warnings
import logging
from datetime import datetime, timedelta
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from bidsinfoglobal import bigclass, functions as fn, output_json, logs, config

# Configuration constants
URL = " "
WEB_URL_NAME = "APTENDERS_IND"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = '%d/%m/%Y %I:%M %p'
START_DAYS_AGO = 1
END_DAYS_AGO = 0
START_PAGE = 1
MAX_RETRIES = 3
PAGE_LOAD_TIMEOUT = 10
ELEMENT_WAIT_TIMEOUT = 8

# Global state variables
scrape_complete = False
scrape_retries = 1

# Initialize logger
logger = logs.Logging(SCRIPT_NAME)


class Scraper:
    """
    Scraper class for APTENDERS_IND tender website.
    Handles web scraping, data extraction, and storage with robust error handling.
    """
    
    def __init__(self):
        """Initialize the scraper with logging and data storage setup."""
        self.total_scraped = 0
        self.pages_parsed = 0
        self.logger = logger
        self.driver = None

        # Suppress warnings and set logging levels
        warnings.filterwarnings("ignore", category=FutureWarning)
        logging.basicConfig(level=logging.ERROR)

        # Initialize data saver
        self.json_saver = output_json.DataSaver(SCRIPT_NAME, fields=config.TD_FIELDS)

        # Start scraping process
        self.logger.log(message="Starting APTENDERS_IND scraper initialization", category='INFO')
        self.main()

        # Save any unsaved data to JSON
        self.json_saver.save_to_json()
        self.logger.log(
            message=f"Scraping completed successfully. Total documents scraped: {self.total_scraped}",
            category='INFO'
        )

    def main(self, start_page=START_PAGE):
        """
        Main execution method for the scraper.
        
        Args:
            start_page (int): Page number to start scraping from
        """
        global scrape_retries
        
        try:
            self.logger.log(message=f"Starting scraper from page {start_page}", category='INFO')
            
            # Initialize Chrome driver
            self._setup_driver()
            
            # Load website
            self._load_website()
            
            # Setup search parameters
            self.search_setup()
            time.sleep(5)
            
            # Navigate to start page
            for i in range(start_page - 1):
                if not self.goto_next_page():
                    self.logger.log(message="Failed to navigate to start page", category='WARNING')
                    break

            # Parse table data
            self.parse_table()
            
        except Exception as e:
            self.logger.log(
                message="Critical error in main execution method",
                category='CRITICAL', 
                exception=e
            )
            scrape_retries -= 1
        finally:
            if self.driver:
                self.driver.quit()
                self.logger.log(message="Chrome driver closed", category='DEBUG')

        # Retry logic
        if not scrape_complete and scrape_retries >= 0:
            self.logger.log(
                message=f"Retrying scraper. Attempts remaining: {scrape_retries}",
                category='INFO'
            )
            self.main(self.pages_parsed + 1)

    def _setup_driver(self):
        """Initialize and configure Chrome driver."""
        try:
            self.driver = fn.init_chrome_driver(options_list=['--headless', '--disable-gpu',
            '--no-sandbox','--disable-dev-shm-usage'])
            self.driver.maximize_window()
            self.logger.log(message="Chrome driver initialized successfully", category='INFO')
        except Exception as e:
            self.logger.log(
                message="Failed to initialize Chrome driver. Terminating script.",
                category='CRITICAL', 
                exception=e
            )
            raise

    def _load_website(self):
        """Load the target website."""
        try:
            fn.load_page(self.driver, url=URL)
            self.logger.log(message="Website loaded successfully", category='INFO')
        except Exception as e:
            self.logger.log(
                message="Failed to load website. Terminating script.",
                category='CRITICAL', 
                exception=e
            )
            raise

    def search_setup(self):
        """Setup search parameters and configure advanced search."""
        self.logger.log(message="Setting up search parameters", category='INFO')
        
        # Click more button to view tenders
        self._click_more_button()
        
        # Setup advanced search with date filters
        self._setup_advanced_search()
        
        # Configure page count
        self.select_page_count()

    def _click_more_button(self):
        """Click the more button to expand tender view."""
        try:
            more_button = WebDriverWait(self.driver, timeout=ELEMENT_WAIT_TIMEOUT).until(
                EC.presence_of_element_located((By.XPATH, "//a[@id='viewCurrentall']"))
            )
            more_button.click()
            self.logger.log(message="Successfully clicked more button to view tenders", category='INFO')
            time.sleep(2)
        except Exception as e:
            self.logger.log(
                message="Error clicking more button",
                category='ERROR', 
                exception=e
            )

    def _setup_advanced_search(self):
        """Configure advanced search with date filters."""
        try:
            # Click advanced search button
            advance_search_button = WebDriverWait(self.driver, timeout=ELEMENT_WAIT_TIMEOUT).until(
                EC.presence_of_element_located((By.XPATH, "//input[@id='Advanced']"))
            )
            advance_search_button.click()
            self.logger.log(message="Advanced search button clicked", category='INFO')

            # Set start date
            start_date_input = WebDriverWait(self.driver, timeout=ELEMENT_WAIT_TIMEOUT).until(
                EC.presence_of_element_located((By.XPATH, "//input[@id='dtTenderOpening1']"))
            )
            start_date_input.send_keys(self.date_after_n_days(START_DAYS_AGO, "%d/%m/%Y"))
            self.logger.log(message=f"Start date set: {self.date_after_n_days(START_DAYS_AGO, '%d/%m/%Y')}", category='INFO')
            time.sleep(2)

            # Set end date
            end_date_input = WebDriverWait(self.driver, timeout=ELEMENT_WAIT_TIMEOUT).until(
                EC.presence_of_element_located((By.XPATH, "//input[@id='dtTenderOpening2']"))
            )
            end_date_input.send_keys(self.date_after_n_days(END_DAYS_AGO, '%d/%m/%Y'))
            self.logger.log(message=f"End date set: {self.date_after_n_days(END_DAYS_AGO, '%d/%m/%Y')}", category='INFO')
            time.sleep(2)

            # Apply search
            apply_button = WebDriverWait(self.driver, timeout=ELEMENT_WAIT_TIMEOUT).until(
                EC.presence_of_element_located((By.XPATH, "//div[@class='dinline vBottom pl10']//input[@id='searchTender']"))
            )
            apply_button.click()
            self.logger.log(message="Search applied successfully", category='INFO')
            time.sleep(3)

        except Exception as e:
            self.logger.log(
                message="Advanced search setup failed",
                category='ERROR', 
                exception=e
            )

    def select_page_count(self):
        """Set the number of records per page to maximum (100)."""
        try:
            page_option = WebDriverWait(self.driver, timeout=ELEMENT_WAIT_TIMEOUT).until(
                EC.presence_of_element_located((By.XPATH, "//select[@name='pagetable13_length']"))
            )
            page_option.click()
            
            # Select 100 records per page
            option_100 = WebDriverWait(self.driver, timeout=ELEMENT_WAIT_TIMEOUT).until(
                EC.presence_of_element_located((By.XPATH, "//option[@value='100']"))
            )
            option_100.click()
            
            self.logger.log(message="Page data limit updated to 100 records per page", category='INFO')
            time.sleep(3)
        except Exception as e:
            self.logger.log(
                message="Error updating page data limit",
                category='ERROR', 
                exception=e
            )

    def parse_table(self):
        """Parse the tender table and extract data from all rows."""
        global scrape_retries, scrape_complete
        
        self.logger.log(message="Starting table parsing", category='INFO')
        
        try:
            # Wait for table to load
            table_rows = WebDriverWait(self.driver, timeout=PAGE_LOAD_TIMEOUT).until(
                EC.presence_of_all_elements_located((By.XPATH, "//table[@id='pagetable13']/tbody/tr"))
            )
            
            self.logger.log(message=f"Found {len(table_rows)} rows to parse", category='INFO')
            
        except Exception as e:
            self.logger.log(
                message="Failed to load table rows",
                category='ERROR', 
                exception=e
            )
            return

        # Parse each row in the table
        row_index = 0
        while row_index < len(table_rows):
            try:
                self._parse_single_row(table_rows[row_index], row_index)
                row_index += 1
                
            except Exception as e:
                self.logger.log(
                    message=f"Error parsing row {row_index}. Moving to next row.",
                    category='ERROR', 
                    exception=e
                )
                row_index += 1
                time.sleep(2)

        # Move to next page after current page is parsed
        self.pages_parsed += 1
        self.logger.log(message=f"Page {self.pages_parsed} parsed successfully", category='INFO')
        
        if self.goto_next_page():
            self.parse_table()
            scrape_retries = 1
        else:
            scrape_complete = True
            self.logger.log(message="No more pages available. Scraping completed.", category='INFO')

    def _parse_single_row(self, row, row_index):
        """Parse a single table row and extract tender data."""
        try:
            # Initialize tender object
            self.td = bigclass.Tenders(WEB_URL_NAME)
            self.td.data['published_date'] = fn.get_dwt()
            self.set_static_values()

            time.sleep(1)  # Reduce scraping rate
            
            # Extract basic information
            self._extract_basic_info(row, row_index)
            
            # Check if date is within range
            date_in_range = self.parse_date(row)
            if not date_in_range:
                self.logger.log(message=f"Row {row_index}: Date not within range, skipping", category='DEBUG')
                return

            # Extract detailed information
            self._extract_detailed_info(row, row_index)
            
            # Get additional details from tender details page
            if self._navigate_to_tender_details(row):
                self._extract_contact_details()
                self.clear_extra_tabs()

            # Clean and store data
            self.clean_data()
            self.json_saver.update(self.td.data)
            
            self.total_scraped += 1
            self.logger.log(
                message=f"Row {row_index}: Tender data successfully extracted and stored. Total scraped: {self.total_scraped}",
                category='INFO'
            )

        except Exception as e:
            self.logger.log(
                message=f"Error parsing row {row_index}",
                category='ERROR', 
                exception=e
            )

    def _extract_basic_info(self, row, row_index):
        """Extract basic tender information from table row."""
        try:
            # Authority name
            authority_element = WebDriverWait(row, timeout=ELEMENT_WAIT_TIMEOUT).until(
                EC.presence_of_element_located((By.XPATH, "./td[1]"))
            )
            self.td.data['authority_name'] = authority_element.text.strip()
            self.logger.log(message=f'Row {row_index}: Authority name extracted successfully', category='DEBUG')
            
        except Exception as e:
            self.logger.log(
                message=f'Row {row_index}: Error extracting authority name',
                category='ERROR', 
                exception=e
            )

    def _extract_detailed_info(self, row, row_index):
        """Extract detailed tender information from table row."""
        try:
            # Tender title and description
            title_element = row.find_element(By.XPATH, './td[5]')
            title_text = title_element.text.strip()
            self.td.data['tender_title'] = title_text
            self.td.data['description'] = title_text
            self.logger.log(message=f'Row {row_index}: Tender title and description extracted', category='DEBUG')

            # Tender number and UID
            tender_id = row.find_element(By.XPATH, './td[2]').text.strip()
            ifb_no = row.find_element(By.XPATH, './td[3]').text.split(",")[0].strip()
            tender_no = f"{tender_id}, {ifb_no}"
            self.td.data['tender_no'] = tender_no
            self.td.data['uid'] = tender_no
            self.logger.log(message=f'Row {row_index}: Tender number and UID extracted', category='DEBUG')

            # Closing date
            try:
                closing_date = row.find_element(By.XPATH, './td[8]').text.strip()
                self.td.data['closing_date'] = fn.format_date(closing_date, EXISTING_DATE_FORMAT)
                self.logger.log(message=f'Row {row_index}: Closing date extracted', category='DEBUG')
            except Exception as e:
                self.td.data['closing_date'] = fn.date_after_n_months(6, fn.get_dwt())
                self.logger.log(
                    message=f'Row {row_index}: Using fallback closing date',
                    category='WARNING', 
                    exception=e
                )

            # Estimated cost
            try:
                cost_text = row.find_element(By.XPATH, './td[8]').text.strip()
                self.td.data['estimated_cost'] = cost_text.replace("₹", "").replace(",", "").strip()
                self.logger.log(message=f'Row {row_index}: Estimated cost extracted', category='DEBUG')
            except Exception as e:
                self.logger.log(
                    message=f'Row {row_index}: Error extracting estimated cost',
                    category='ERROR', 
                    exception=e
                )

        except Exception as e:
            self.logger.log(
                message=f'Row {row_index}: Error extracting detailed information',
                category='ERROR', 
                exception=e
            )

    def _navigate_to_tender_details(self, row):
        """Navigate to tender details page to extract additional information."""
        try:
            # Find and click tender details link
            details_link = WebDriverWait(row, timeout=ELEMENT_WAIT_TIMEOUT).until(
                EC.presence_of_element_located((By.XPATH, './td[9]/a[1]'))
            )
            
            # Open in new tab
            ActionChains(self.driver).key_down(Keys.CONTROL).click(details_link).key_up(Keys.CONTROL).perform()
            time.sleep(2)

            # Switch to new tab
            self.goto_tab(-1)
            
            # Wait for page to load
            try:
                WebDriverWait(self.driver, timeout=ELEMENT_WAIT_TIMEOUT).until(
                    EC.presence_of_element_located((By.XPATH, "//span[@id='VTMSBodyContent_lblAddressValue']"))
                )
            except:
                # Try alternative tab if first attempt fails
                self.goto_tab(1)
                WebDriverWait(self.driver, timeout=ELEMENT_WAIT_TIMEOUT).until(
                    EC.presence_of_element_located((By.XPATH, "//span[@id='VTMSBodyContent_lblAddressValue']"))
                )

            self.logger.log(message='Successfully navigated to tender details page', category='DEBUG')
            return True
            
        except Exception as e:
            self.logger.log(
                message='Failed to navigate to tender details page',
                category='ERROR', 
                exception=e
            )
            return False

    def _extract_contact_details(self):
        """Extract contact details from tender details page."""
        try:
            # Address
            address_element = self.driver.find_element(By.XPATH, "//span[@id='VTMSBodyContent_lblAddressValue']")
            address = address_element.text.strip()
            self.td.data['address'] = f"{address}, Andhra Pradesh, India"
            self.logger.log(message='Contact details: Address extracted successfully', category='DEBUG')

            # Telephone
            telephone_element = self.driver.find_element(By.XPATH, "//span[@id='VTMSBodyContent_lblContactDetailsValue']")
            self.td.data['telephone'] = telephone_element.text.strip()
            self.logger.log(message='Contact details: Telephone extracted successfully', category='DEBUG')

            # Email
            email_element = self.driver.find_element(By.XPATH, "//span[@id='VTMSBodyContent_lblsEMailValue']")
            self.td.data['email'] = email_element.text.strip()
            self.logger.log(message='Contact details: Email extracted successfully', category='DEBUG')

            # Contact person
            contact_element = self.driver.find_element(By.XPATH, "//span[@id='VTMSBodyContent_lblOfficerInvitingBidsValue']")
            self.td.data['contact_person'] = contact_element.text.strip()
            self.logger.log(message='Contact details: Contact person extracted successfully', category='DEBUG')

            # EMD
            # emd_element = self.driver.find_element(By.XPATH, "(//span[@id='lblBidSecurityPayableValue'])[1]")
            # self.td.data['emd'] = emd_element.text.strip()
            # self.logger.log(message='Contact details: EMD extracted successfully', category='DEBUG')

            try:
                emd_element = self.driver.find_element(
                    By.XPATH, "(//span[@id='lblBidSecurityPayableValue'])[1]"
                )
                emd_value = emd_element.text.strip()

                if emd_value in ('', 'NA', '0.00'):
                    self.td.data['emd'] = 'Refer Documents'
                else:
                    self.td.data['emd'] = f"INR {emd_value}"

                self.logger.log(
                    message='Contact details: EMD extracted successfully',
                    category='DEBUG'
                )

            except Exception as e:
                self.td.data['emd'] = 'Refer Documents'
                self.logger.log(
                    message='Contact details: EMD not found, set as Refer Documents',
                    category='WARNING',
                    exception=e
                )

        except Exception as e:
            self.logger.log(
                message='Error extracting contact details from tender details page',
                category='ERROR', 
                exception=e
            )

    def goto_next_page(self):
        """Navigate to the next page if available."""
        try:
            next_page_button = WebDriverWait(self.driver, timeout=ELEMENT_WAIT_TIMEOUT).until(
                EC.presence_of_element_located((By.XPATH, "//a[@class='paginate_button next']"))
            )
            self.driver.execute_script("arguments[0].click();", next_page_button)
            time.sleep(3)
            self.logger.log(message="Successfully navigated to next page", category='DEBUG')
            return True
        except Exception as e:
            self.logger.log(message="No next page available or navigation failed", category='INFO')
            return False

    def parse_date(self, row):
        """
        Parse and validate the published date from table row.
        
        Args:
            row: WebElement representing table row
            
        Returns:
            bool: True if date is within range, False otherwise
        """
        try:
            published_date_element = WebDriverWait(row, timeout=ELEMENT_WAIT_TIMEOUT).until(
                EC.presence_of_element_located((By.XPATH, "./td[7]"))
            )
            published_date_text = published_date_element.text.strip()
            
            # Format date
            published_date = fn.format_date(published_date_text, EXISTING_DATE_FORMAT)
            
            # Check if date is within threshold
            if fn.is_date_within_threshold(published_date, START_DAYS_AGO, END_DAYS_AGO) != 0:
                self.logger.log(
                    message=f"Published date '{published_date}' is not within the specified threshold ({START_DAYS_AGO} to {END_DAYS_AGO} days ago)",
                    category='DEBUG'
                )
                return False

            self.td.data['original_published_date'] = published_date
            self.logger.log(message='Published date extracted and validated successfully', category='DEBUG')
            return True
            
        except Exception as e:
            self.logger.log(
                message='Failed to parse published date',
                category='WARNING', 
                exception=e
            )
            return False

    def set_static_values(self):
        """Set static values for tender data fields."""
        static_values = {
            'tender_type': "Live",
            'tender_competition': "Not-Specified",
            'country': "India",
            'regions': "South Asia, Asia",
            'funding_agency': "Self-Funded"
        }
        
        for key, value in static_values.items():
            self.td.data[key] = value
            
        self.logger.log(message='Static values set successfully', category='DEBUG')

    def clean_data(self):
        """Clean and format the tender data."""
        try:
            self.td.cleanup(filler='', translate_fields=[])
            self.logger.log(message='Data cleaned and formatted successfully', category='DEBUG')
        except Exception as e:
            self.logger.log(
                message='Error during data cleanup',
                category='ERROR', 
                exception=e
            )

    def goto_tab(self, tab_index):
        """
        Switch to a specific browser tab.
        
        Args:
            tab_index (int): Index of the tab to switch to
        """
        try:
            self.driver.switch_to.window(self.driver.window_handles[tab_index])
        except Exception as e:
            self.logger.log(
                message=f'Error switching to tab {tab_index}',
                category='ERROR', 
                exception=e
            )

    def clear_extra_tabs(self):
        """Close all extra tabs and return to the main tab."""
        try:
            for tab in self.driver.window_handles[1:]:
                self.driver.switch_to.window(tab)
                self.driver.close()
            
            # Return to main tab
            self.driver.switch_to.window(self.driver.window_handles[0])
            self.logger.log(message='Extra tabs closed successfully', category='DEBUG')
            
        except Exception as e:
            self.logger.log(
                message='Error closing extra tabs',
                category='ERROR', 
                exception=e
            )

    def date_after_n_days(self, days_ago, date_format):
        """
        Calculate date that is N days ago from today.
        
        Args:
            days_ago (int): Number of days ago
            date_format (str): Format string for the output date
            
        Returns:
            str: Formatted date string
        """
        today = datetime.now()
        previous_date = today - timedelta(days=days_ago)
        return previous_date.strftime(date_format)


if __name__ == '__main__':
    try:
        logger.log(message="Starting APTENDERS_IND scraper execution", category='INFO')
        Scraper()
        logger.log(message="APTENDERS_IND scraper execution completed successfully", category='INFO')
    except Exception as e:
        logger.log(
            message="Critical error during scraper execution",
            category='CRITICAL', 
            exception=e
        )