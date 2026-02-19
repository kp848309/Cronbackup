import base64
import io
import time
import warnings
import logging

import numpy as np
from PIL import Image, ImageFilter
import easyocr

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from bidsinfoglobal import bigclass, functions as fn, output_json, logs, config


START_DAYS_AGO = 1
END_DAYS_AGO = 0

logger = logs.Logging("TD_KarnatakaTenders_IND")


class Scraper:
    def __init__(self):
        self.URL = r"https://kppp.karnataka.gov.in/#/portal/searchTender/live"
        self.WEB_URL_NAME = "KarnatakaTenders_IND"
        self.EXISTING_DATE_FORMAT = '%d-%m-%Y %H:%M:%S'
        self.total_scraped = 0
        self.pages_parsed = 0
        self.logger = logger

        # Ignoring all warnings from modules
        warnings.filterwarnings("ignore", category=FutureWarning)

        # Suppress all logs below ERROR level
        logging.basicConfig(level=logging.ERROR)

        self.td = bigclass.Tenders(self.WEB_URL_NAME)
        self.json_saver = output_json.DataSaver(self.td.data['script_name'], fields=config.TD_FIELDS)

        # Filling in static fields
        self.td.data['tender_type'] = "Live"
        self.td.data['tender_competition'] = "Not-Specified"
        self.td.data['country'] = "India"
        self.td.data['documents'] = self.URL

        try:
            self.main()
        except Exception as e:
            self.logger.log(message=f"Exception while running script.",
                            category='ERROR', exception=e)

        # Save any unsaved data to json
        self.json_saver.save_to_json()
        self.logger.log(f"All data stored as JSON. SCRAPED {self.total_scraped} documents.",
                        category='INFO')

    def main(self, start_page=1, start_section='Goods'):
        self.pages_parsed = start_page - 1
        # Setting up the chromedriver
        try:
            self.driver = fn.init_chrome_driver(options_list=['--headless', '--disable-gpu',
            '--no-sandbox','--disable-dev-shm-usage'])
            self.logger.log(message=f"Initialized chromedriver.",
                            category='INFO')
        except Exception as e:
            self.logger.log(message="Chromedriver could not be initialized. TERMINATING SCRIPT.",
                            category='CRITICAL', exception=e)

        # Loading website
        try:
            fn.load_page(self.driver, url=self.URL)
            self.logger.log(message=f"Webpage loaded successfully.",
                            category='INFO')
        except Exception as e:
            self.logger.log(message="Page could not be loaded. TERMINATING SCRIPT.",
                            category='CRITICAL', exception=e)

        self.driver.maximize_window()

        # Solving captcha
        if self.enter_captcha():
            self.translate()
            self.logger.log(message=f"Navigating to page {start_page} for scraping.",
                            category='INFO')
            for i in range(start_page - 1):
                self.goto_next_page(section=start_section)
            # Scraping data
            self.parse(start_section=start_section)

        self.driver.quit()

    def try_captcha(self):
        # Collecting captcha as base 64 image
        try:
            canvas_base64 = self.driver.execute_script("""
                var canvas = document.getElementById('captcahCanvas');
                return canvas.toDataURL('image/png').substring(22);
            """)
        except Exception as e:
            self.logger.log(message=f"Error fetching captcha image",
                            category='ERROR', exception=e)
            return ''

        # Cleaning up the captcha image
        try:
            image = base64.b64decode(canvas_base64)
            image = Image.open(io.BytesIO(image))
            image = image.convert('L')
            image = image.point(lambda x: 0 if x < 200 else 255)
            image = image.filter(ImageFilter.MedianFilter(size=3))
            self.logger.log(message='Successfully processed image for captcha detection.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message=f"Error processing captcha image",
                            category='ERROR', exception=e)
            return ''

        # Decoding Captcha
        try:
            reader = easyocr.Reader(['en'])
            captcha_text = reader.readtext(np.array(image), decoder='beamsearch', detail=0,
                                           allowlist="0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ")
            self.logger.log(message='Captcha image decoded. Trying to see if it is correct.',
                            category='DEBUG')
            return captcha_text
        except Exception as e:
            self.logger.log(message=f"Error detecting captcha image",
                            category='ERROR', exception=e)
            return ''

    def enter_captcha(self):
        # Captcha available retries. If captcha not solved after 30 retries, the script terminates.
        retries = 30

        captcha_box = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, 'div.captcha-actions'))
        )

        input_field = captcha_box.find_element(By.CSS_SELECTOR, 'input[type="text"]')
        check_button = captcha_box.find_element(By.CSS_SELECTOR, 'input[type="button"]')
        refresh_button = captcha_box.find_element(By.CLASS_NAME, 'reload')

        while retries > 0:
            captcha = self.try_captcha()
            input_field.send_keys(captcha)
            time.sleep(1)
            check_button.click()

            try:
                # Checking if next page has loaded to confirm captcha validity.
                WebDriverWait(self.driver, timeout=2).until(
                    EC.presence_of_element_located((By.ID, 'stepper'))
                )
                self.logger.log(message='Captcha verification successful.',
                                category='DEBUG')
                return True
            except:
                self.logger.log(message='Captcha verification unsuccessful.',
                                category='DEBUG')
                retries -= 1
                input_field.clear()
                refresh_button.click()
                time.sleep(1)

        self.logger.log(message="Ran out of retries for detecting captcha. TERMINATING SCRIPT.",
                        category='CRITICAL')
        return False

    def translate(self):
        # Translating website to English
        try:
            tr_button = self.driver.find_element(By.CLASS_NAME, 'language-ka')
            tr_button.click()
            self.logger.log(message="Successfully translated page to English.",
                            category='INFO')
        except Exception as e:
            self.logger.log(message="Error translating page. TERMINATING SCRIPT.",
                            category='CRITICAL', exception=e)

    def parse(self, start_section='Goods'):
        if start_section == 'Goods':
            # Parsing Goods sections
            self.logger.log(message="Parsing section: Goods",
                            category='INFO')
            status = self.parse_table(section='Goods')

            if status == 'NOT DONE':
                self.json_saver.save_to_csv()
                self.logger.log(f"All data stored as JSON. SCRAPED {self.total_scraped} documents.",
                                category='INFO')
                self.main(start_page=self.pages_parsed+1, start_section='Goods')

        if start_section == 'Goods' or start_section == 'Works':
            # Parsing Works sections
            self.pages_parsed = 0
            self.logger.log(message="Parsing section: Works",
                            category='INFO')
            works_section = WebDriverWait(self.driver, timeout=5).until(
                EC.element_to_be_clickable((By.ID, 'stepperTabLabel1'))
            )
            self.driver.execute_script("arguments[0].click();", works_section)
            time.sleep(1)
            status = self.parse_table(section='Works')

            if status == 'NOT DONE':
                self.json_saver.save_to_csv()
                self.logger.log(f"All data stored as JSON. SCRAPED {self.total_scraped} documents.",
                                category='INFO')
                self.main(start_page=self.pages_parsed+1, start_section='Works')

        # Parsing Services sections
        self.pages_parsed = 0
        self.logger.log(message="Parsing section: Services",
                        category='INFO')
        services_section = WebDriverWait(self.driver, timeout=5).until(
            EC.element_to_be_clickable((By.ID, 'stepperTabLabel2'))
        )
        self.driver.execute_script("arguments[0].click();", services_section)
        time.sleep(1)
        self.click_search_button()
        time.sleep(1)

        status = self.parse_table(section='Services')

        if status == 'NOT DONE':
            self.json_saver.save_to_csv()
            self.logger.log(f"All data stored as JSON. SCRAPED {self.total_scraped} documents.",
                            category='INFO')
            self.main(start_page=self.pages_parsed + 1, start_section='Services')

    def parse_table(self, section):
        MAX_RETRIES = 2
        row_index = 1
        retries = MAX_RETRIES

        # Parsing through all 20 rows in current page
        while row_index <= 20:
            try:
                self.click_search_button()
                time.sleep(1)
                table_row = WebDriverWait(self.driver, timeout=10).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, f'#{section.lower()} > tbody > tr:nth-child({row_index})'))
                )
                rows = WebDriverWait(self.driver, timeout=10).until(
                    EC.presence_of_all_elements_located((By.CSS_SELECTOR, f'#{section.lower()} > tbody > tr'))
                )
                total_docs_in_page = len(rows)
                if row_index > total_docs_in_page:
                    self.logger.log(f"All documents parsed in the {section} section.",
                                    category='INFO')
                    return 'DONE'

                self.logger.log(message=f'Parsing document {row_index} of page {self.pages_parsed + 1} for scraping.',
                                category='DEBUG')
                # Collecting fields that are available in table
                self.td.data['published_date'] = fn.get_dwt()
                match section:
                    case 'Goods' | 'Services':
                        self.collect_table_data_for_goods_and_services(table_row)
                    case 'Works':
                        self.collect_table_data_for_works(table_row)
                # If published date is within threshold, continue scraping, if above threshold, move on to the next one,
                # and if below threshold, exit script.
                date_threshold = fn.is_date_within_threshold(self.td.data['original_published_date'],
                                                             start_days_ago=START_DAYS_AGO, end_days_ago=END_DAYS_AGO)
                if date_threshold == -1:
                    return 'DONE'
                elif date_threshold == 1:
                    row_index += 1
                    retries = MAX_RETRIES
                    continue

                self.logger.log(message=f'Parsed document is within given threshold.',
                                category='DEBUG')
                # Locating the document button and opening the document
                menu_button = table_row.find_element(By.CSS_SELECTOR, f'td.kebab > lib-icon.menu > img')

                # menu_button.click()
                self.driver.execute_script("arguments[0].click();", menu_button)

                # Parsing document with one retry
                try:
                    self.parse_doc(section)
                except Exception as e:
                    self.logger.log(message=f"Error parsing document {row_index} of page {self.pages_parsed + 1} in {section} section. Retrying again.",
                                    category='ERROR', exception=e)
                    try:
                        self.parse_doc(section)
                    except Exception as e:
                        self.logger.log(message=f"Error parsing document {row_index} of page {self.pages_parsed + 1} in {section} section. Moving on to the next one",
                                        category='ERROR', exception=e)

                self.driver.back()
                self.logger.log(message=f'Going back to the previous page',
                                category='DEBUG')
                time.sleep(1)
                if not self.enter_captcha():
                    return 'NOT DONE'

                # Selecting the given section
                if section == 'Services':
                    services_section = self.driver.find_element(By.ID, 'stepperTabLabel2')
                    self.driver.execute_script("arguments[0].click();", services_section)
                    self.click_search_button()
                    time.sleep(1)
                elif section == 'Works':
                    works_section = self.driver.find_element(By.ID, 'stepperTabLabel1')
                    self.driver.execute_script("arguments[0].click();", works_section)
                    time.sleep(1)

                # Locating to the current page being scraped
                for _ in range(self.pages_parsed):
                    self.goto_next_page(section)

                row_index += 1
                retries = MAX_RETRIES
            except Exception as e:
                if retries == 0:
                    self.logger.log(message=f"Ran out of retries. Document isn't loading. TERMINATING SCRIPT.",
                                    category='CRITICAL', exception=e)
                    return 'NOT DONE'
                else:
                    self.logger.log(
                        message=f"Error occurred while parsing page {self.pages_parsed + 1} in {section} section. RETRYING AGAIN.",
                        category='ERROR', exception=e)
                    row_index += 1
                    retries -= 1
                    time.sleep(3)

        # Moving to the next page after page has been parsed
        self.pages_parsed += 1
        self.logger.log(message=f"Pages parsed: {self.pages_parsed} in section {section}",
                        category='INFO')
        if self.goto_next_page(section):
            return self.parse_table(section)
        else:
            return 'DONE'

    def click_search_button(self):
        button = WebDriverWait(self.driver, timeout=5).until(
            EC.presence_of_element_located((By.ID, 'sendButton'))
        )
        self.driver.execute_script("arguments[0].click();", button)

    def goto_next_page(self, section):
        next_page_button = WebDriverWait(self.driver, timeout=5).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, f'#pagination{section.lower()} > div > div > #pagination-controls > ul > li.pagination-next > a'))
        )
        if 'disabled' in next_page_button.get_attribute('class'):
            self.logger.log(message=f"No more pages to parse.",
                            category='INFO')
            return False
        self.driver.execute_script("arguments[0].click();", next_page_button)
        time.sleep(1)
        return True

    def collect_table_data_for_goods_and_services(self, table_row):
        published_date = table_row.find_element(By.XPATH, './td[8]').text
        published_date = fn.format_date(published_date, self.EXISTING_DATE_FORMAT)
        self.td.data['original_published_date'] = published_date
        self.logger.log(message=f'Successfully scraped original_published_date field.',
                        category='DEBUG')

        self.td.data['closing_date'] = fn.format_date(table_row.find_element(By.XPATH, './td[9]').text,
                                                      self.EXISTING_DATE_FORMAT)
        self.logger.log(message=f'Successfully scraped closing_date field.',
                        category='DEBUG')

        self.td.data['address'] = table_row.find_element(By.XPATH, './td[3]').text
        self.logger.log(message=f'Successfully scraped address field.',
                        category='DEBUG')

        self.td.data['estimated_cost'] = table_row.find_element(By.XPATH, './td[7]').text
        self.logger.log(message=f'Successfully scraped estimated_cost field.',
                        category='DEBUG')

    def collect_table_data_for_works(self, table_row):
        published_date = table_row.find_element(By.XPATH, './td[9]').text
        published_date = fn.format_date(published_date, self.EXISTING_DATE_FORMAT)
        self.td.data['original_published_date'] = published_date
        self.logger.log(message=f'Successfully scraped original_published_date field.',
                        category='DEBUG')

        self.td.data['closing_date'] = fn.format_date(table_row.find_element(By.XPATH, './td[10]').text,
                                                      self.EXISTING_DATE_FORMAT)
        self.logger.log(message=f'Successfully scraped closing_date field.',
                        category='DEBUG')

        self.td.data['address'] = table_row.find_element(By.XPATH, './td[3]').text
        self.logger.log(message=f'Successfully scraped address field.',
                        category='DEBUG')

        self.td.data['estimated_cost'] = table_row.find_element(By.XPATH, './td[8]').text
        self.logger.log(message=f'Successfully scraped estimated_cost field.',
                        category='DEBUG')

    def parse_doc(self, section):
        WebDriverWait(self.driver, 10).until(
            EC.presence_of_element_located((By.XPATH, '/html/body/app-root/div[1]/div[5]/app-view-details/div/lib-card-label/div/lib-card-label[1]/div/div[4]/div[2]/span'))
        )
        self.logger.log(message=f'Opened document for scraping all necessary data.',
                        category='DEBUG')

        # Collecting info data
        info_card = self.driver.find_element(By.ID, 'tenderInformation')
        try:
            self.td.data['authority_name'] = info_card.find_element(By.XPATH, './div/div[4]/div[2]/span').text
            self.logger.log(message=f'Successfully scraped authority_name field.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message=f'Could not scrape authority_name field.',
                            category='WARNING', exception=e)
            self.td.data['authority_name'] = None

        try:
            self.td.data['tender_title'] = info_card.find_element(By.XPATH, './div/div[2]/div[2]/span').text
            self.logger.log(message=f'Successfully scraped tender_title field.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message=f'Could not scrape tender_title field.',
                            category='WARNING', exception=e)
            self.td.data['tender_title'] = None

        try:
            if section == 'Services':
                desc = info_card.find_element(By.XPATH, './div/div[9]/div[2]/span')
            else:
                desc = info_card.find_element(By.XPATH, './div/div[6]/div[2]/span')
            self.td.data['description'] = desc.text
            self.logger.log(message=f'Successfully scraped description field.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message=f'Could not scrape description field.',
                            category='WARNING', exception=e)
            self.td.data['description'] = None

        try:
            self.td.data['tender_no'] = info_card.find_element(By.XPATH, './div/div[1]/div[2]/span').text
            self.logger.log(message=f'Successfully scraped tender_no field.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message=f'Could not scrape tender_no field.',
                            category='WARNING', exception=e)
            self.td.data['tender_no'] = None

        # Collecting contact data
        contact_card = self.driver.find_element(By.ID, 'Contactinformation')
        try:
            self.td.data['contact_person'] = contact_card.find_element(By.XPATH, './div/div[1]/div[2]/span').text
            self.logger.log(message=f'Successfully scraped contact_person field.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message=f'Could not scrape contact_person field.',
                            category='WARNING', exception=e)
            self.td.data['contact_person'] = None

        try:
            telephone = contact_card.find_element(By.XPATH, './div/div[2]/div[2]/span').text
            self.logger.log(message=f'Successfully scraped telephone field.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message=f'Could not scrape telephone field.',
                            category='WARNING', exception=e)
            telephone = None

        try:
            mobile = contact_card.find_element(By.XPATH, './div/div[3]/div[2]/span').text
            self.logger.log(message=f'Successfully scraped mobile field.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message=f'Could not scrape mobile field.',
                            category='WARNING', exception=e)
            mobile = None

        # Collecting amount data
        amount_card = self.driver.find_element(By.ID, 'amountDetails')
        try:
            self.td.data['emd'] = None
            for amt_element in amount_card.find_elements(By.CSS_SELECTOR, 'div.card > div'):
                title, value = amt_element.find_elements(By.CSS_SELECTOR, 'div')
                title, value = title.text, value.text
                if title == "Amount of Earnest Money Deposit(INR):":
                    self.td.data['emd'] = value

            self.logger.log(message=f'Successfully scraped emd field.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message=f'Could not scrape emd field.',
                            category='WARNING', exception=e)
            self.td.data['emd'] = None

        try:
            self.td.cleanup(filler='---')
            self.logger.log(message=f'Successfully cleaned and formatted document fields.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message=f'Error cleaning up the document fields.',
                            category='ERROR', exception=e)

        # Handling missing data and additional formatting
        if self.td.data['emd'] is None:
            self.td.data['emd'] = 'Refer Document'

        if self.td.data['estimated_cost'] is None:
            self.td.data['estimated_cost'] = 'Refer Document'

        self.td.data['address'] = ('' if self.td.data['address'] is None else self.td.data['address'] + ' ') + "Karnataka India"

        # Cleaning mobile and telephone data manually
        mobile = None if mobile == '---' else mobile
        telephone = None if telephone == '---' else telephone

        if mobile and telephone:
            self.td.data['telephone'] = telephone + ", " + mobile
        elif mobile or telephone:
            self.td.data['telephone'] = mobile if mobile else telephone

        self.logger.log(message=f'Script specific cleaning and formatting completed.',
                        category='DEBUG')

        # Adding data to log queue
        self.json_saver.update(self.td.data)
        self.logger.log(message=f'Document data added to csv.',
                        category='DEBUG')

        self.total_scraped += 1
        self.logger.log(message=f"Documents scraped in this session: {self.total_scraped}. Current Page: {self.pages_parsed + 1}",
                        category='INFO')


if __name__ == '__main__':
    try:
        Scraper()
    except Exception as e:
        logger.log(message="Error while running script.",
                   category='ERROR', exception=e)
