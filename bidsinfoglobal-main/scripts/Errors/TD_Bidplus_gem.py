import os
import time
import warnings
import logging
import shutil
from pathlib import Path

import pdfplumber
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from bidsinfoglobal import bigclass, functions as fn, output_json, logs, config


URL = "https://bidplus.gem.gov.in/all-bids"
WEB_URL_NAME = "Bidplus_gem"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = '%d-%m-%Y'
EXISTING_DATETIME_FORMAT = '%d-%m-%Y %I:%M %p'
START_DAYS_AGO = 1
END_DAYS_AGO = 0

logger = logs.Logging(SCRIPT_NAME)


class Scraper:
    def __init__(self):
        self.total_scraped = 0
        self.pages_parsed = 0
        self.logger = logger

        # Ignoring all warnings from modules
        warnings.filterwarnings("ignore", category=FutureWarning)

        # Suppress all logs below ERROR level
        logging.basicConfig(level=logging.ERROR)

        self.json_saver = output_json.DataSaver(SCRIPT_NAME, fields=config.TD_FIELDS)
        self.pdf_path = self.create_temp_file()

        try:
            self.main()
        except Exception as e:
            self.logger.log(message=f"Exception while running script.",
                            category='ERROR', exception=e)

        # Save any unsaved data to json
        self.json_saver.save_to_json()
        self.logger.log(f"All data stored as JSON.",
                        category='INFO')


    def main(self, start_page=1):
        # Setting up the chromedriver
        try:
            self.driver = fn.init_chrome_driver(options_list=['--headless', '--disable-gpu',
            '--no-sandbox','--disable-dev-shm-usage'],
                                                exp_options_dict={
                                                    'prefs':
                                                        {
                                                            "download.default_directory": str(self.pdf_path),
                                                            "download.prompt_for_download": False,
                                                            "plugins.always_open_pdf_externally": True
                                                        }
                                                })
            self.logger.log(message=f"Initialized chromedriver.",
                            category='INFO')
        except Exception as e:
            self.logger.log(message="Chromedriver could not be initialized. TERMINATING SCRIPT.",
                            category='CRITICAL', exception=e)

        # Loading website
        try:
            fn.load_page(self.driver, url=URL)
            self.logger.log(message=f"Webpage loaded successfully.",
                            category='INFO')
        except Exception as e:
            self.logger.log(message="Page could not be loaded. TERMINATING SCRIPT.",
                            category='CRITICAL', exception=e)

        self.driver.maximize_window()
        self.sort_by_latest_first()

        if start_page > 1:
            self.logger.log(message=f'Navigating to page {start_page} for scraping',
                            category='INFO')
        for i in range(start_page - 1):
            self.goto_next_page()
        self.pages_parsed = start_page - 1

        if self.parse_table() == 'NOT DONE':
            self.driver.quit()
            self.json_saver.save_to_csv()
            self.main(start_page=self.pages_parsed + 1)
        else:
            self.driver.quit()

    def parse_table(self):
        MAX_RETRIES = 2
        row_index = 1
        retries = MAX_RETRIES

        table_rows = WebDriverWait(self.driver, timeout=5).until(
            EC.presence_of_all_elements_located((By.CSS_SELECTOR, '#bidCard > div.card'))
        )

        # Parsing through all rows in the current page
        while row_index <= len(table_rows):
            bid_no = ra_no = None
            try:
                table_row = WebDriverWait(self.driver, timeout=3).until(
                    EC.presence_of_element_located((By.XPATH, f'/html/body/div[2]/div[5]/div[2]/div[{row_index + 1}]'))
                )
                self.logger.log(message=f'Parsing document {row_index} of page {self.pages_parsed + 1}.',
                                category='INFO')

                # Initializing tender object
                self.td = bigclass.Tenders(WEB_URL_NAME)
                self.td.data['published_date'] = fn.get_dwt()
                self.set_static_values()

                # Collecting fields that are available in table
                try:
                    bid_no = table_row.find_element(By.CSS_SELECTOR, ':scope > div.block_header > p:nth-child(1) > a')
                    self.logger.log(message=f'Successfully scraped bid_no field.',
                                    category='DEBUG')
                except:
                    self.logger.log(message=f'Error scraping bid_no field.',
                                    category='ERROR')

                try:
                    ra_no = table_row.find_element(By.CSS_SELECTOR, ':scope > div.block_header > p:nth-child(3) > a')
                    self.logger.log(message=f'Successfully scraped ra_no field.',
                                    category='DEBUG')
                except:
                    self.logger.log(message=f'ra_no field not present.',
                                    category='DEBUG')

                try:
                    self.td.data['uid'] = self.td.data['tender_no'] = ra_no.text if ra_no else bid_no.text
                    self.logger.log(message=f'Successfully scraped tender_no field.',
                                    category='DEBUG')
                except:
                    self.logger.log(message=f'Error scraping tender_no field.',
                                    category='ERROR')

                try:
                    self.td.data['original_published_date'] = fn.format_date(table_row.find_element(By.CSS_SELECTOR, ':scope > div.card-body > div.row > div.col-md-3 > div.row:nth-child(1) > span.start_date').text.strip(), EXISTING_DATETIME_FORMAT)
                    self.logger.log(message=f'Successfully scraped original_published_date field.',
                                    category='DEBUG')
                    threshold = fn.is_date_within_threshold(self.td.data['original_published_date'],
                                                            start_days_ago=START_DAYS_AGO, end_days_ago=END_DAYS_AGO)
                    if threshold == 1:
                        row_index += 1
                        self.logger.log(message=f'Published date is not within given threshold.',
                                        category='DEBUG')
                        continue
                    elif threshold == -1:
                        self.logger.log(message=f'All documents within the given threshold have been parsed.',
                                        category='INFO')
                        return 'DONE'
                except:
                    self.logger.log(message=f'Error scraping published_date field.',
                                    category='ERROR')

                try:
                    self.td.data['closing_date'] = fn.format_date(table_row.find_element(By.CSS_SELECTOR, ':scope > div.card-body > div.row > div.col-md-3 > div.row:nth-child(2) > span.end_date').text.strip(),
                                                                  EXISTING_DATETIME_FORMAT)
                    self.logger.log(message=f'Successfully scraped closing_date field.',
                                    category='DEBUG')
                except:
                    self.logger.log(message=f'Error scraping closing_date field.',
                                    category='ERROR')

                # Downloading the PDF
                pdf_path = self.download_pdf(bid_no, ra_no)

                # Defaulting to the first taba and clearing all extra tabs
                self.goto_tab(0)
                self.clear_extra_tabs()

                # Parsing the document with one retry if the PDF has been downloaded
                if pdf_path:
                    try:
                        self.parse_doc(pdf_path)
                    except Exception as e:
                        self.logger.log("Error parsing document. Retrying again.",
                                        category="ERROR", exception=e)
                        try:
                            self.parse_doc(pdf_path)
                        except Exception as e:
                            self.logger.log("Cannot parse document. Moving on to the next one.",
                                            category="ERROR", exception=e)

                # Clearing PDF directory
                self.clear_dir()

                row_index += 1
                retries = MAX_RETRIES
            except Exception as e:
                if retries == 0:
                    self.logger.log(
                        message=f"Ran out of retries. Table data isn't loading. TERMINATING SCRIPT.",
                        category='CRITICAL', exception=e)
                    return 'NOT DONE'
                else:
                    self.logger.log(
                        message=f"Error occurred while parsing table (row={row_index}). Moving on to the next one.",
                        category='ERROR', exception=e)
                    retries -= 1
                    row_index += 1
                    time.sleep(3)

        # Moving to the next page after page has been parsed
        self.pages_parsed += 1
        self.logger.log(message=f"Pages parsed: {self.pages_parsed}",
                        category='INFO')
        if self.goto_next_page():
            return self.parse_table()
        else:
            return 'DONE'

    def set_static_values(self):
        # Filling in static fields
        self.td.data['telephone'] = "Refer Documents"
        self.td.data['email'] = "Refer Documents"
        self.td.data['contact_person'] = "Refer Documents"
        self.td.data['estimated_cost'] = "Refer Documents"
        self.td.data['emd'] = "Refer Documents"
        self.td.data['address'] = "India"
        self.td.data['tender_type'] = "Live"
        self.td.data['tender_competition'] = "Not-Specified"
        self.td.data['country'] = "India"
        self.td.data['regions'] = "South Asia, SAARC, Asia, Asia Pacific"
        self.td.data['funding_agency'] = "Self-Funded"

    def sort_by_latest_first(self):
        try:
            WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.ID, 'currentSort'))
            ).click()

            WebDriverWait(self.driver, timeout=3).until(
                EC.presence_of_element_located((By.ID, 'Bid-Start-Date-Latest'))
            ).click()

            self.logger.log(message="Data has been sorted by latest bid start date.",
                            category='INFO')
        except Exception as e:
            self.logger.log(message="Error sorting data by latest bid start date.",
                            category='CRITICAL', exception=e)
            exit()
        time.sleep(1)

    def goto_next_page(self):
        next_page_button = WebDriverWait(self.driver, timeout=5).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, '#light-pagination > a:last-of-type'))
        )

        if next_page_button.get_attribute('class') == 'page-link next':
            self.driver.execute_script("arguments[0].click();", next_page_button)
            time.sleep(0.5)
            return True
        else:
            return False

    def download_pdf(self, bid_no, ra_no, timeout=5):
        try:
            if ra_no:
                ra_no.click()
                filename = 'GeM-RA-' + ra_no.get_attribute('href').split('/')[-1].strip() + '.pdf'
                self.td.data['documents'] = ra_no.get_attribute('href')
                self.logger.log(message=f'Successfully scraped documents field.',
                                category='DEBUG')
            else:
                bid_no.click()
                filename = 'GeM-Bidding-' + bid_no.get_attribute('href').split('/')[-1].strip() + '.pdf'
                self.td.data['documents'] = bid_no.get_attribute('href')
                self.logger.log(message=f'Successfully scraped documents field.',
                                category='DEBUG')

            self.logger.log(message=f"Downloading PDF file '{filename}'...",
                            category='DEBUG')

            file_path = os.path.join(self.pdf_path, filename)

            start_time = time.time()
            while not os.path.exists(file_path):
                if time.time() - start_time > timeout:
                    break
                time.sleep(0.5)

            try:
                self.goto_tab(1)
            except:
                pass

            # Starting download manually if multiple schedules are present
            if not os.path.exists(file_path):
                link_anchor = WebDriverWait(self.driver, timeout=3).until(
                    EC.presence_of_element_located((By.XPATH, '/html/body/div[2]/div/div/ditab-contenv/div[3]/div[2]/p[2]/a'))
                )

                link_anchor.click()
                file_path = file_path[:file_path.rindex('.')] + '-' + link_anchor.get_attribute('href').split('/')[-1].strip() + '.pdf'

                start_time = time.time()
                while not os.path.exists(file_path):
                    if time.time() - start_time > timeout:
                        self.logger.log(message=f"Timeout reached. PDF file '{filename}' was not downloaded.",
                                        category='ERROR')
                        return None
                    time.sleep(0.5)

            self.logger.log(message=f"PDF file '{filename}' downloaded",
                            category='DEBUG')

            return file_path
        except Exception as e:
            self.logger.log(message="Error downloading PDF.",
                            category='ERROR', exception=e)

    def clear_dir(self):
        try:
            dir = Path(self.pdf_path)

            if dir.exists() and dir.is_dir():
                for item in dir.iterdir():
                    if item.is_file():
                        item.unlink()
                    elif item.is_dir():
                        shutil.rmtree(item)
            self.logger.log(message="Cleared the entire PDF directory.",
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message="Error clearing the PDF directory.",
                            category='ERROR', exception=e)

    def goto_tab(self, n):
        self.driver.switch_to.window(self.driver.window_handles[n])

    def clear_extra_tabs(self):
        for tab in self.driver.window_handles[1:]:
            self.driver.switch_to.window(tab)
            self.driver.close()
        self.driver.switch_to.window(self.driver.window_handles[0])

    def parse_doc(self, pdf_path):
        data_dict = {
            'ministry/state': False,
            'department': False,
            'organisation': False,
            'item category': False
        }

        # Collecting data
        flag = False
        with pdfplumber.open(pdf_path) as pdf:
            for page in pdf.pages:
                table_rows = page.extract_table()
                for row in table_rows:
                    for key in data_dict.keys():
                        if key in row[0].lower():
                            data_dict[key] = row[1]
                            if key == 'item category':
                                self.td.data['tender_title'] = self.td.data['description'] = row[1]
                                self.logger.log(message=f'Successfully scraped tender_title & description fields.',
                                                category='DEBUG')

                    if False not in data_dict.values():
                        flag = True
                        break
                if flag:
                    break

        self.form_authority_name(data_dict['ministry/state'], data_dict['department'], data_dict['organisation'])

        # Adding data to log queue
        self.clean_data()
        self.json_saver.update(self.td.data)
        self.logger.log(message=f'Document data added to csv.',
                        category='INFO')

        self.total_scraped += 1
        self.logger.log(message=f"Documents scraped in this session: {self.total_scraped}. Current Page: {self.pages_parsed + 1}",
                        category='INFO')

    def form_authority_name(self, ministry, dept, org):
        authority_name = []
        for item in (ministry, dept, org):
            if not(item is None or item.lower() == 'na' or item.lower() == 'n/a'):
                authority_name.append(item)

        if authority_name:
            self.td.data['authority_name'] = ', '.join(authority_name)
            self.logger.log(message=f'Successfully scraped authority_name field.',
                            category='DEBUG')

    def clean_data(self):
        # Cleaning data and additional formatting
        try:
            self.td.cleanup(filler='Na', translate_fields=['authority_name', 'description'])

            self.logger.log(message=f'Successfully cleaned and formatted document fields.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message=f'Error cleaning up the document fields.',
                            category='ERROR', exception=e)

    @staticmethod
    def form_address(postal, town, postcode, subdiv, country):
        address = []
        for i in [postal, town, postcode, subdiv, country]:
            if i is not None:
                address.append(i)

        return ', '.join(address)

    @staticmethod
    def create_temp_file():
        file_path = Path(__file__).resolve().parent / f"temp_{WEB_URL_NAME}_{fn.datetime.now().strftime('%Y-%m-%d_%H-%M-%S')}"
        file_path.mkdir(parents=True, exist_ok=True)
        return file_path


if __name__ == '__main__':
    try:
        scraper = Scraper()
        shutil.rmtree(scraper.pdf_path)
    except Exception as e:
        logger.log(message="Error while running script.",
                   category='ERROR', exception=e)
