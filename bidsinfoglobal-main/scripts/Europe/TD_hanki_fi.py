import time, re
import warnings
import logging
from datetime import datetime, timedelta
from deep_translator import GoogleTranslator
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.common.exceptions import NoSuchElementException
from bidsinfoglobal import bigclass, functions as fn, output_json, logs, config


URL = "https://www.hankintailmoitukset.fi/en/search"
WEB_URL_NAME = "hanki_fi"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = '%d.%m.%Y %H:%M'
START_DAYS_AGO = 1
END_DAYS_AGO = 0
scrape_complete = False
scrape_retries = 1

logger = logs.Logging(SCRIPT_NAME)

class Scraper:
    def __init__(self):
        self.total_scraped = 0
        self.logger = logger

        # Ignoring all warnings from modules
        warnings.filterwarnings("ignore", category=FutureWarning)

        # Suppress all logs below ERROR level
        logging.basicConfig(level=logging.ERROR)

        self.json_saver = output_json.DataSaver(SCRIPT_NAME, fields=config.TD_FIELDS)

        self.main()

        # Save any unsaved data to json
        self.json_saver.save_to_json()
        self.logger.log(f"All data stored as JSON. SCRAPED {self.total_scraped} documents.",
                        category='INFO')

    def set_static_values(self):
        # Filling in static fields
        self.td.data['contact_person'] = "Refer Documents"
        self.td.data['telephone'] = "Refer Documents"
        self.td.data['fax_number'] = "Refer Documents"
        self.td.data['tender_type'] = "Live"
        self.td.data['tender_competition'] = "Not-Specified"
        self.td.data['funding_agency'] = "Self-Funded"
        self.td.data['emd'] = "Refer Documents"
        self.td.data['regions'] = 'Northern Europe, Europe'
        self.td.data['country'] = "Finland"
        self.td.data['closing_date'] = (datetime.today() + timedelta(days=180)).date().strftime('%Y/%m/%d')
        self.td.data['description'] = "Refer Documents"
        self.td.data['estimated_cost'] = "Refer Documents"

    def main(self):
        global scrape_retries
        try:
            # Setting up the chromedriver
            try:
                self.driver = fn.init_chrome_driver(options_list=['--headless', '--disable-gpu',
            '--no-sandbox','--disable-dev-shm-usage'], translate=True)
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

            self.set_state()
            self.parse_table()
        except Exception as e:
            self.logger.log(message=f"Exception while running script.",
                            category='ERROR', exception=e)
            scrape_retries -= 1

        self.driver.quit()

    def set_state(self):
        try:
            WebDriverWait(self.driver, timeout=3).until(
                EC.presence_of_element_located((By.ID, 'checkbox27'))
            )
            p_i_n =self.driver.find_element(By.XPATH, '//input[@value = "PriorInformationNotices"]/parent::div')
            if 'notChecked' not in p_i_n.get_attribute('class'):
                p_i_n.click()
                self.logger.log(message = 'Selected prior Information notices')
        except Exception as e:
            self.logger.log(message="Error setting state to slect 'prior Information notices'.",
                            category='ERROR', exception=e)
        try:
            c_n = self.driver.find_element(By.XPATH, '//input[@value = "ContractNotices"]/parent::div')
            if 'notChecked' not in c_n.get_attribute('class'):
                c_n.click()
                self.logger.log(message = 'Selected prior Information notices')
        except Exception as e:
            self.logger.log(message="Error setting state to slect 'Contract notices'.",
                            category='ERROR', exception=e)

        try:
            self.click_button('Search', By.XPATH, "//button[contains(@class,'btn-search-filter')]")
            pub_from_input = WebDriverWait(self.driver, timeout=3).until(
                EC.presence_of_element_located((By.ID, 'published_after'))
            )

            pub_to_input = WebDriverWait(self.driver, timeout=3).until(
                EC.presence_of_element_located((By.ID, 'published_before'))
            )

            pub_from_input.send_keys(self.get_days_ago(START_DAYS_AGO))
            pub_to_input.send_keys(self.get_days_ago(END_DAYS_AGO))
            self.logger.log(message="Published date filter set.",
                            category='INFO')
            time.sleep(0.5)
            self.click_button('Seach button clicked',By.XPATH, "//button[contains(@class,'btn-select')]" )

        except Exception as e:
            self.logger.log(message="Error setting published date filter.",
                            category='ERROR', exception=e)

    def parse_table(self):
        global scrape_retries, scrape_complete
        MAX_RETRIES = 2
        row_index = 20
        retries = MAX_RETRIES

        rows_text = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_all_elements_located((By.XPATH, "//strong[contains(text(),'notices')]"))
        )[0].text
        total_rows = int(re.search(r'\d+',rows_text).group())
        print('Total Number ofrows: ', total_rows)
        while row_index <= total_rows:
            try:
                try:
                    WebDriverWait(self.driver, timeout=10).until(
                        EC.presence_of_all_elements_located((By.CSS_SELECTOR, f'tbody>tr:nth-child({row_index})'))
                    )
                    table_row = self.driver.find_element(By.CSS_SELECTOR, f'tbody>tr:nth-child({row_index})')
                except NoSuchElementException:
                    self.show_more()
                    time.sleep(5)
                    table_row = self.driver.find_element(By.CSS_SELECTOR, f'tbody>tr:nth-child({row_index})')

                self.driver.execute_script("arguments[0].scrollIntoView();", table_row)
                self.logger.log(message=f'Parsing document {row_index}.',category='INFO')

                self.clear_extra_tabs()
                # Initializing tender object
                self.td = bigclass.Tenders(WEB_URL_NAME)
                self.td.data['published_date'] = fn.get_dwt()
                self.set_static_values()

                self.get_text('tender_title', By.XPATH, './td[2]/a', table_row)
                self.check_get_text('closing_date', By.XPATH, './td[5]/span', table_row)
                self.get_text('original_published_date', By.XPATH, './td[4]/span', table_row)
                self.get_text('authority_name', By.XPATH, './td[6]/span', table_row)

                check = self.click_go('tender page', By.XPATH, './td[2]/a', table_row)
                if check:
                    try:
                        WebDriverWait(self.driver, timeout=10).until(
                            EC.presence_of_all_elements_located((By.XPATH, '//*[contains(@class,"categoryList")]'))
                        )
                        self.get_cpv_codes('cpv_codes', By.XPATH, '//div[contains(text(),"Procurement vocabulary code")]/following-sibling::div')
                        self.get_text('tender_no', By.XPATH, '//span[text()="Notice Hilma-number"]/following-sibling::span')
                        self.get_text('uid', By.XPATH, '//span[text()="Notice Hilma-number"]/following-sibling::span')
                        time.sleep(0.5)
                        self.check_get_text('description', By.XPATH, '//div[contains(text(),"Short description of procurement")]/following-sibling::div/div/p')
                        self.td.data['documents'] = self.driver.current_url

                        # Participation tab
                        button = self.driver.find_element(By.XPATH, '//*[contains(@class,"categoryList")]/li[4]')
                        self.driver.execute_script("arguments[0].scrollIntoView();",button)
                        time.sleep(0.5)
                        button.click()
                        element = WebDriverWait(self.driver, timeout=10).until(
                                    EC.presence_of_all_elements_located((By.XPATH, "//div[contains(@class,'d-print-none')]/div[contains(@class,'notice-public-contact')]/div[1]"))
                                )[0]
                        self.driver.execute_script("arguments[0].scrollIntoView();",element)
                        time.sleep(0.5)
                        self.check_get_text('contact_person', By.XPATH, "./div/div[contains(text(),'Name')]/parent::div/div[2]/div", element)
                        self.check_get_text('email', By.XPATH, "./div/div[contains(text(),'mail')]/parent::div/div[2]/div", element)
                        self.check_get_text('telephone', By.XPATH, "./div/div[contains(text(),'phone')]/parent::div/div[2]/div", element)
                        # Buyer Organisation tab

                        button = self.driver.find_element(By.XPATH, '//*[contains(@class,"categoryList")]/li[5]')
                        self.driver.execute_script("arguments[0].scrollIntoView();",button)
                        time.sleep(1)
                        button.click()
                        element = WebDriverWait(self.driver, timeout=10).until(
                                    EC.presence_of_all_elements_located((By.XPATH, "//div[contains(@class,'d-print-none')]/div[contains(@class,'notice-public-')]/div/div[1]/div[3]"))
                                )[0]
                        self.driver.execute_script("arguments[0].scrollIntoView();",element)
                        time.sleep(0.5)
                        self.get_address(element)
                        self.goto_tab(0)
                    except:
                        self.logger.log(
                            message=f"Unable to load tender", category='WARNING')
                        self.goto_tab(0)

                self.clear_extra_tabs()                    
                self.clean_data()
                self.json_saver.update(self.td.data)
                self.logger.log(message=f'Document data added to csv.',
                                category='INFO')

                self.total_scraped += 1
                self.logger.log(
                    message=f"Documents scraped in this session: {self.total_scraped}.",
                    category='INFO')

                row_index += 1
                retries = MAX_RETRIES

            except Exception as e:
                if retries == 0:
                    self.logger.log(
                        message=f"Ran out of retries. Table data isn't loading. TERMINATING SCRIPT.",
                        category='CRITICAL', exception=e)

                    return
                else:
                    self.logger.log(
                        message=f"Error occurred while parsing table (row={row_index}). Moving on to the next one.",
                        category='ERROR', exception=e)

                    retries -= 1
                    row_index += 1
                    time.sleep(3)


    def show_more(self):
        show_more = self.driver.find_element(By.XPATH, '//*[contains(text(), "Show more")]')
        self.driver.execute_script("arguments[0].scrollIntoView();", show_more)
        show_more.click()

    def goto_tab(self, n):
        self.driver.switch_to.window(self.driver.window_handles[n])

    def clear_extra_tabs(self):
        for tab in self.driver.window_handles[1:]:
            self.driver.switch_to.window(tab)
            self.driver.close()
        self.driver.switch_to.window(self.driver.window_handles[0])

    def clean_data(self):
        # Cleaning data and additional formatting
        try:
            self.td.cleanup(filler='', translate_fields=['authority_name', 'description', 'country', 'cpv_codes', 'tender_title'])
            self.logger.log(message=f'Successfully cleaned and formatted document fields.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message=f'Error cleaning up the document fields.',
                            category='ERROR', exception=e)

    def get_address(self, element):
        try:
            try:
                street = element.find_element(By.XPATH, "./div/div[contains(text(),'Postal address')]/following-sibling::div/div").text
            except:
                street = ''
            try:
                postcode = element.find_element(By.XPATH, "./div/div[contains(text(),'code')]/following-sibling::div/div").text
            except:
                postcode = ''
            try:
                town = element.find_element(By.XPATH, "./div/div[contains(text(),'Town')]/following::div[1]").text
            except:
                town = ''
            try:
                country = element.find_element(By.XPATH, "./div/div[contains(text(),'Country')]/following::div[1]").text
            except:
                country = ''

            self.td.data['address'] = self.form_address(street, postcode, town, country)
            self.logger.log(message='Successfully scraped Address field.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message='Could not scrape Address field.',
                            category='WARNING',exception=e)

    def form_address(self, street, postcode, town, country):
        address = []
        for i in [street, postcode, town, country]:
            if i is not None:
                address.append(i)
        return ', '.join(address)

    def get_text(self, value, by, path, element=None):
        if not element:
            element = self.driver
        try:
            self.td.data[value] = element.find_element(by, path).text
            self.logger.log(message=f'Successfully scraped {value} field.', category='DEBUG')
        except Exception as e:
            self.logger.log(message=f'Error scraping {value} field.',category='ERROR', exception=e)

    def check_get_text(self, value, by, path, element=None):
        if not element:
            element = self.driver
        try:
            check = element.find_element(by, path).text
            if check:
                self.td.data[value] = element.find_element(by, path).text
                self.logger.log(message=f'Successfully scraped {value} field.', category='DEBUG')
        except Exception as e:
            self.logger.log(message=f'Error scraping {value} field.',category='ERROR', exception=e)

    def click_go(self, value, by, path, element=None):
        if not element:
            element = self.driver
        try:
            link = WebDriverWait(element, timeout=15).until(
                            EC.presence_of_element_located((by,path))
                        )
            self.driver.execute_script(f"window.open('{link.get_attribute('href')}', '_blank');")
            # ActionChains(self.driver).key_down(Keys.CONTROL).click(tender_profile_link).key_up(Keys.CONTROL).perform()
            self.goto_tab(1)
            check = True
            self.logger.log(message=f"Successfully opened {value} page.", category='DEBUG')
        except Exception as e:
            self.logger.log(message=f"Error {e} while opening {value} page.",
                                    category='ERROR', exception=e)
            check = False
        return check

    def click_button(self, value, by, path, element=None):
        if not element:
            element = self.driver
        try:
            button = WebDriverWait(element, timeout=3).until(
                EC.presence_of_element_located((by,path))
            )
            self.driver.execute_script("arguments[0].click();", button)
            self.logger.log(message=f"Successfully opened {value} page.", category='DEBUG')
        except Exception as e:
            self.logger.log(message=f"Error {e} while opening {value} page.", category='ERROR')
    
    def get_cpv_codes(self, value, by, path, element=None):
        if not element:
            element = self.driver
        try:
            cpv_codes = element.find_element(by, path).text
            if cpv_codes:
                self.td.data['cpv_codes'] = re.findall(r'\b\d{8}\b', cpv_codes)

                self.logger.log(message='Successfully scraped CPV codes field.',
                                category='DEBUG')
        except:
            self.logger.log(message='Could not scrape CPV codes field.',
                            category='WARNING')

    @staticmethod
    def get_days_ago(days_ago):
        date = (datetime.today() - timedelta(days=days_ago)).date()
        return date.strftime('%d-%m-%Y')

if __name__ == '__main__':
    try:
        Scraper()
    except Exception as e:
        logger.log(message="Error while running script.",
                   category='ERROR', exception=e)