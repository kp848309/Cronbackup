import time
import warnings
import logging
import re
from datetime import datetime, timedelta
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.action_chains import ActionChains
from bidsinfoglobal import bigclass, functions as fn, output_json, logs, config

# Constants
URL = "https://www.simap.ch/fr?newestPubTypes=%5B%22advance_notice%22%2C%22tender%22%2C%22competition%22%2C%22study_contract%22%5D&projectSubTypes=%5B%22competition%22%2C%22service%22%2C%22construction%22%2C%22supply%22%2C%22study_contract%22%5D"
WEB_URL_NAME = "Simap_CH"
SCRIPT_NAME = f"TD_{WEB_URL_NAME}"
EXISTING_DATE_FORMAT = '%d.%m.%Y'
START_DAYS_AGO = 1
END_DAYS_AGO = 0
START_PAGE = 1
MAX_RETRIES = 2
DATE_MATCHED_RETRY_LIMIT = 100

# Configure logging
logger = logs.Logging(SCRIPT_NAME)
logging.basicConfig(level=logging.ERROR)
warnings.filterwarnings("ignore", category=FutureWarning)

class Scraper:
    def __init__(self, url, web_url_name, script_name, existing_date_format, start_days_ago, end_days_ago, start_page):
        self.url = url
        self.web_url_name = web_url_name
        self.script_name = script_name
        self.existing_date_format = existing_date_format
        self.start_days_ago = start_days_ago
        self.end_days_ago = end_days_ago
        self.start_page = start_page
        self.total_scraped = 0
        self.pages_parsed = 0
        self.scrape_complete = False
        self.scrape_retries = 1
        self.date_matched_retry = DATE_MATCHED_RETRY_LIMIT
        self.global_break = False
        self.driver = None
        self.json_saver = output_json.DataSaver(self.script_name, fields=config.TD_FIELDS)
        self.tender_selector = None
        self.table_rows_len = 0

        self.logger = logger
        self.logger.log(
            f"Starting data fetching between dates {self.date_after_n_days(self.start_days_ago, '%d/%m/%Y')} to "
            f"{self.date_after_n_days(self.end_days_ago, '%d/%m/%Y')}.",
            category='INFO'
        )

        self.run()

    def run(self):
        """Main method to orchestrate the scraping process."""
        try:
            self.initialize_driver()
            self.load_initial_page()
            self.handle_cookie_consent()
            self.goto_page(self.start_page)
            self.scrape_pages()
        except Exception as e:
            self.logger.log(f"Critical error in script execution.", category='CRITICAL', exception=e)
        finally:
            self.cleanup()

    def initialize_driver(self):
        """Initialize Chrome WebDriver with specified options."""
        chrome_options = [
            '--headless',
            '--no-sandbox',
            '--disable-dev-shm-usage',
            '--disable-blink-features=AutomationControlled',
            '--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        ]
        try:
            self.driver = fn.init_chrome_driver(options_list=chrome_options)
            self.driver.maximize_window()
            self.logger.log("Initialized ChromeDriver.", category='INFO')
        except Exception as e:
            self.logger.log("Failed to initialize ChromeDriver.", category='CRITICAL', exception=e)
            raise

    def load_initial_page(self):
        """Load the initial webpage."""
        try:
            fn.load_page(self.driver, url=self.url)
            self.logger.log("Webpage loaded successfully.", category='INFO')
        except Exception as e:
            self.logger.log("Failed to load webpage.", category='CRITICAL', exception=e)
            raise

    def handle_cookie_consent(self):
        """Handle cookie consent popup."""
        cookie_accept_selectors = [
            "//button[contains(text(), 'Accept') or contains(text(), 'Accepter') or contains(text(), 'Akzeptieren')]",
            "//button[@id='cookie-accept']",
            "//button[contains(@class, 'cookie') and contains(@class, 'accept')]",
            "//button[contains(@class, 'accept')]",
            "//a[contains(text(), 'Continue') or contains(text(), 'Continuer')]"
        ]
        try:
            for selector in cookie_accept_selectors:
                try:
                    cookie_btn = WebDriverWait(self.driver, 5).until(
                        EC.element_to_be_clickable((By.XPATH, selector))
                    )
                    cookie_btn.click()
                    self.logger.log("Cookie consent accepted.", category='INFO')
                    time.sleep(2)
                    return
                except:
                    continue
            self.logger.log("No cookie consent button found, continuing.", category='INFO')
        except Exception as e:
            self.logger.log("Error handling cookie consent, continuing.", category='WARNING', exception=e)

    def wait_for_page_load(self, timeout=30):
        """Wait for the page to fully load and locate tender elements."""
        try:
            WebDriverWait(self.driver, timeout).until(
                lambda driver: driver.execute_script("return document.readyState") == "complete"
            )
            time.sleep(3)  # Allow dynamic content to load

            possible_selectors = [
                "//article[contains(@class, 'simap')]",
                "//div[contains(@class, 'tender') or contains(@class, 'project') or contains(@class, 'listing') or contains(@class, 'result')]",
                "//tr[contains(@class, 'row')]",
                "//li[contains(@class, 'item')]",
                "//div[@role='article']",
                "//article",
                "//div[contains(@class, 'card')]"
            ]

            for selector in possible_selectors:
                try:
                    elements = self.driver.find_elements(By.XPATH, selector)
                    if elements:
                        self.logger.log(f"Found {len(elements)} elements with selector: {selector}", category='INFO')
                        return selector, elements
                except:
                    continue

            self.logger.log("No tender elements found.", category='WARNING')
            return None, []
        except Exception as e:
            self.logger.log("Error waiting for page load.", category='ERROR', exception=e)
            return None, []

    def goto_page(self, page_number):
        """Navigate to the specified page."""
        if page_number <= self.pages_parsed:
            return
        for _ in range(page_number - self.pages_parsed - 1):
            if not self.goto_next_page():
                break

    def scrape_pages(self):
        """Main loop to scrape all pages."""
        while not self.scrape_complete and self.scrape_retries > 0:
            try:
                selector, elements = self.wait_for_page_load()
                if not elements:
                    self.logger.log("No tender elements found on page.", category='CRITICAL')
                    break
                self.tender_selector = selector
                self.table_rows_len = len(elements)
                self.parse_table()
            except Exception as e:
                self.logger.log(f"Error scraping page {self.pages_parsed + 1}. Retries left: {self.scrape_retries}", category='ERROR', exception=e)
                self.scrape_retries -= 1
                self.pages_parsed += 1
                self.goto_page(self.pages_parsed + 1)

    def parse_table(self):
        """Parse all rows in the current page."""
        try:
            table_rows = WebDriverWait(self.driver, 10).until(
                EC.presence_of_all_elements_located((By.XPATH, self.tender_selector))
            )[-self.table_rows_len:]
        except Exception as e:
            self.logger.log("Could not locate table rows.", category='ERROR', exception=e)
            return

        for row_index, row in enumerate(table_rows):
            if self.global_break:
                self.logger.log("Fetched all data within published date range.", category='INFO')
                return
            try:
                self.td = bigclass.Tenders(self.web_url_name)
                self.td.data['published_date'] = fn.get_dwt()
                self.set_static_values()

                link_selectors = [
                    ".//a",
                    ".//a[contains(@href, '/')]",
                    ".//a[contains(@class, 'link')]"
                ]
                url = None
                for selector in link_selectors:
                    try:
                        link_element = row.find_element(By.XPATH, selector)
                        url = link_element.get_attribute('href')
                        if url:
                            break
                    except:
                        continue

                if not url:
                    self.logger.log(f"No URL found for row {row_index}, skipping.", category='WARNING')
                    continue

                self.td.data['documents'] = url
                if self.tender_details_page(url=url) and self.parse_date(row=row):
                    self.scrape_tender_details()
                    self.clean_data()
                    self.json_saver.update(self.td.data)
                    self.total_scraped += 1
                    self.logger.log(
                        f"Scraped document {self.total_scraped}. Current Page: {self.pages_parsed + 1}",
                        category='INFO'
                    )
                self.clear_extra_tabs()

            except Exception as e:
                self.logger.log(f"Error parsing row {row_index}.", category='ERROR', exception=e)
                time.sleep(2)

        self.pages_parsed += 1
        self.logger.log(f"Pages parsed: {self.pages_parsed}", category='INFO')
        if not self.goto_next_page():
            self.scrape_complete = True
        else:
            self.parse_table()

    def scrape_tender_details(self):
        """Scrape tender details from the details page."""
        fields = {
            'authority_name': {
                'selectors': [
                    '//h3[contains(text(), "Service")]/following-sibling::p[1]',
                    '//h5[contains(text(), "Service")]/following-sibling::p[1]',
                    '//h3[contains(text(), "Service")]/following-sibling::div/p[1]',
                    '//div[contains(@class, "authority")]//p[1]',
                    '//div[contains(@class, "contact")]//p[1]'
                ],
                'transform': lambda text: text.strip().split("\n")[0].strip()
            },
            'address': {
                'selectors': [
                    '//h3[contains(text(), "Service")]/following-sibling::p[2]',
                    '//h3[contains(text(), "Service")]/following-sibling::div/p',
                    '//div[contains(@class, "address")]//p',
                    '//h5[contains(text(), "Adresse")]/following-sibling::p'
                ],
                'transform': lambda text: text.strip().replace('\n', ' ')
            },
            'telephone': {
                'selectors': [
                    '//a[contains(@href,"tel:")]',
                    '//p[contains(text(), "Tel") or contains(text(), "Téléphone")]'
                ]
            },
            'fax_number': {
                'selectors': [
                    '//a[contains(@href,"fax:")]',
                    '//p[contains(text(), "Fax")]'
                ],
                'required': False
            },
            'email': {
                'selectors': [
                    '//a[contains(@href,"mailto:")]',
                    '//p[contains(text(), "Email") or contains(text(), "E-mail")]'
                ],
                'transform': lambda text: text.strip() if fn.is_valid_email(text.strip()) else 'Refer Documents'
            },
            'tender_title': {
                'selectors': [
                    "//h1[1]",
                    "//h1",
                    "//h2[1]",
                    "//div[contains(@class, 'title')]//h1"
                ]
            },
            'cpv_codes': {
                'selectors': [
                    "//h5[contains(text(),'CPV principal')]/following-sibling::li",
                    "//div[contains(text(), 'CPV')]/following-sibling::div",
                    "//span[contains(text(), 'CPV')]/following-sibling::span"
                ],
                'transform': lambda text: text.strip().replace('\n', ' ')
            },
            'description': {
                'selectors': [
                    "//h5[contains(text(),'Objet et étendue du marché')]/following-sibling::div",
                    "//div[contains(@class, 'description')]",
                    "//div[contains(@class, 'object')]",
                    "//p[contains(text(), 'Objet') or contains(text(), 'Description')]"
                ]
            },
            'closing_date': {
                'selectors': [
                    "//h5[contains(text(),'Remise de l'offre')]/following-sibling::p[1]",
                    "//h5[contains(text(),'Délai de soumission')]/following-sibling::p[1]",
                    "//div[contains(text(), 'Remise')]/following-sibling::div",
                    "//span[contains(text(), 'échéance')]/following-sibling::span"
                ],
                'transform': lambda text: fn.format_date(text.strip().split(" ")[0], self.existing_date_format) or fn.date_after_n_months(6, fn.get_dwt())
            }
        }

        for field_name, config in fields.items():
            self.scrape_field(field_name, config['selectors'], config.get('transform'), config.get('required', True))

    def scrape_field(self, field_name, selectors, transform_func=None, required=True):
        """Generic function to scrape a field with multiple selector fallbacks."""
        for selector in selectors:
            try:
                element = self.driver.find_element(By.XPATH, selector)
                text = element.text.strip()
                if text:
                    self.td.data[field_name] = transform_func(text) if transform_func else text
                    self.logger.log(f"Scraped {field_name}: {text[:50]}...", category='DEBUG')
                    return
            except:
                continue
        if required:
            self.logger.log(f"Failed to scrape {field_name}.", category='ERROR')
            self.td.data[field_name] = 'Refer Documents' if field_name not in ['cpv_codes', 'big_ref_no', 'sectors'] else None
        else:
            self.logger.log(f"{field_name} not found.", category='DEBUG')

    def parse_date(self, row):
        """Parse published date from the tender details page."""
        date_selectors = [
            "//div[@id='appeldoffres']/ul/li[2]",
            "//div[contains(@class, 'date')]",
            "//span[contains(@class, 'date')]",
            "//div[contains(text(), 'Publié')]/following-sibling::div",
            "//p[contains(text(), 'Date')]",
            "//h5[contains(text(), 'Date de publication')]/following-sibling::p",
            "//p[contains(text(), 'Publié le')]"
        ]
        try:
            for selector in date_selectors:
                try:
                    element = WebDriverWait(self.driver, 5).until(
                        EC.presence_of_element_located((By.XPATH, selector))
                    )
                    published_date = element.text.strip()
                    date_match = re.search(r'\d{1,2}\.\d{1,2}\.\d{4}', published_date)
                    if date_match:
                        published_date = date_match.group(0)
                    published_date = fn.format_date(published_date, self.existing_date_format)
                    in_range = fn.is_date_within_threshold(published_date, self.start_days_ago, self.end_days_ago)
                    if in_range != 0:
                        self.date_matched_retry -= 1
                        self.logger.log(f"Published date '{published_date}' out of range. Retries left: {self.date_matched_retry}", category='INFO')
                        if self.date_matched_retry <= 0:
                            self.global_break = True
                        return False
                    self.td.data['original_published_date'] = published_date
                    self.logger.log(f"Scraped published_date: {published_date}", category='DEBUG')
                    return True
                except:
                    continue
            self.logger.log("Could not scrape published_date.", category='WARNING')
            return False
        except Exception as e:
            self.logger.log(f"Error parsing date.", category='ERROR', exception=e)
            return False

    def tender_details_page(self, url, retries=MAX_RETRIES):
        """Navigate to the tender details page."""
        try:
            self.driver.execute_script(f"window.open('{url}', '_blank');")
            self.goto_tab(1)
            time.sleep(5)  # Increased sleep for dynamic load
            return True
        except Exception as e:
            if retries == 0:
                self.logger.log("Failed to load tender details page after retries.", category='ERROR', exception=e)
                self.clear_extra_tabs()
                return False
            self.logger.log(f"Error loading tender details page. Retries left: {retries}", category='ERROR', exception=e)
            time.sleep(2)
            self.clear_extra_tabs()
            return self.tender_details_page(url, retries - 1)

    def set_static_values(self):
        """Set static field values for the tender."""
        self.td.data.update({
            'tender_type': "Live",
            'tender_competition': "Not-Specified",
            'country': "Switzerland",
            'regions': "Central Europe, Europe",
            'funding_agency': "Self-Funded"
        })

    def clean_data(self):
        """Clean and format tender data."""
        try:
            self.td.cleanup(filler='', translate_fields=['authority_name', 'address', 'description', 'cpv_codes', 'tender_title'])
            for key, value in self.td.data.items():
                if value is None and key not in ['cpv_codes', 'big_ref_no', 'sectors']:
                    self.td.data[key] = 'Refer Documents'
            self.logger.log("Cleaned and formatted document fields.", category='DEBUG')
        except Exception as e:
            self.logger.log("Error cleaning document fields.", category='ERROR', exception=e)

    def goto_tab(self, index):
        """Switch to a specific browser tab."""
        try:
            self.driver.switch_to.window(self.driver.window_handles[index])
        except Exception as e:
            self.logger.log(f"Error switching to tab {index}.", category='ERROR', exception=e)

    def clear_extra_tabs(self):
        """Close all extra browser tabs except the main one."""
        try:
            for tab in self.driver.window_handles[1:]:
                self.driver.switch_to.window(tab)
                self.driver.close()
            self.driver.switch_to.window(self.driver.window_handles[0])
        except Exception as e:
            self.logger.log("Error clearing extra tabs.", category='ERROR', exception=e)

    def goto_next_page(self):
        """Navigate to the next page of results."""
        next_page_selectors = [
            "//button[contains(text(), 'More') or contains(text(), 'Next') or contains(text(), 'Suivant') or contains(text(), 'Weiter') or contains(text(), 'Avanti')]",
            "//button[contains(@class, 'next') or contains(@class, 'more')]",
            "//a[contains(text(), 'Next') or contains(text(), 'Suivant') or contains(text(), 'Weiter') or contains(text(), 'Avanti')]",
            "//button[@id=':r0:']"
        ]
        try:
            for selector in next_page_selectors:
                try:
                    element = WebDriverWait(self.driver, 5).until(
                        EC.element_to_be_clickable((By.XPATH, selector))
                    )
                    self.driver.execute_script("arguments[0].click();", element)
                    self.logger.log(f"Moved to page {self.start_page}", category='INFO')
                    self.start_page += 1
                    time.sleep(3)
                    return True
                except:
                    continue
            self.logger.log("No next page button found.", category='INFO')
            return False
        except Exception as e:
            self.logger.log("Error navigating to next page.", category='ERROR', exception=e)
            return False

    def date_after_n_days(self, days, format_str="%d/%m/%Y"):
        """Return a date string for n days ago."""
        return (datetime.now() - timedelta(days=days)).strftime(format_str)

    def cleanup(self):
        """Save data and close the driver."""
        try:
            self.json_saver.save_to_json()
            self.logger.log(f"Saved {self.total_scraped} documents to JSON.", category='INFO')
        except Exception as e:
            self.logger.log("Error saving data to JSON.", category='ERROR', exception=e)
        finally:
            if self.driver:
                try:
                    self.driver.quit()
                    self.logger.log("Closed ChromeDriver.", category='INFO')
                except Exception as e:
                    self.logger.log("Error closing ChromeDriver.", category='ERROR', exception=e)

if __name__ == '__main__':
    try:
        Scraper(
            url=URL,
            web_url_name=WEB_URL_NAME,
            script_name=SCRIPT_NAME,
            existing_date_format=EXISTING_DATE_FORMAT,
            start_days_ago=START_DAYS_AGO,
            end_days_ago=END_DAYS_AGO,
            start_page=START_PAGE
        )
    except Exception as e:
        logger.log("Error running scraper.", category='CRITICAL', exception=e)