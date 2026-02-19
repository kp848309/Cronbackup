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

from bidsinfoglobal import bigclass, functions as fn, output_json, logs, config


URL = "https://www.etenders.gov.ie/epps/prepareAdvancedSearch.do?type=cftFTS"
WEB_URL_NAME = "etenders_ie"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = '%d/%m/%Y %H:%M:%S'
START_DAYS_AGO = 1
END_DAYS_AGO = 0
START_PAGE = 1
scrape_complete = False
scrape_retries = 1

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

        self.main()

        # Save any unsaved data to json
        self.json_saver.save_to_json()
        self.logger.log(f"All data stored as JSON. SCRAPED {self.total_scraped} documents.",
                        category='INFO')

    def main(self, start_page=START_PAGE):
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
            time.sleep(15)
            self.click_search_button()

            # Going to start page
            for i in range(start_page - 1):
                self.goto_next_page()

            self.parse_table()
        except Exception as e:
            self.logger.log(message=f"Exception while running script.",
                            category='ERROR', exception=e)
            scrape_retries -= 1

        self.driver.quit()

        if not scrape_complete and scrape_retries >= 0:
            self.main(self.pages_parsed + 1)

    def set_state(self):
        # Setting state to 'Tender Submission'
        try:
            state_select = WebDriverWait(self.driver, timeout=3).until(
                EC.presence_of_element_located((By.ID, 'Status'))
            )
            Select(state_select).select_by_value('cft.status.tender.submission')
            self.logger.log(message="Set workspace status as 'Tender submission'.",
                            category='INFO')
        except Exception as e:
            self.logger.log(message="Error setting workspace status as 'Tender submission'.",
                            category='ERROR', exception=e)

        try:
            from_input = WebDriverWait(self.driver, timeout=3).until(
                EC.presence_of_element_located((By.XPATH, '//input[@id = "PublicationFromDateLbl"]'))
            )

            to_input = WebDriverWait(self.driver, timeout=3).until(
                EC.presence_of_element_located((By.XPATH, '//input[@id = "PublicationUntilDateLbl"]'))
            )
            from_input.click()
            self.select_date(self.get_days_ago(START_DAYS_AGO))
            to_input.click()
            self.select_date(self.get_days_ago(END_DAYS_AGO))
            self.logger.log(message="Published date filter set.",
                            category='INFO')
            time.sleep(0.5)
        except Exception as e:
            self.logger.log(message="Error setting published date filter.",
                            category='ERROR', exception=e)

    def click_search_button(self):
        # Clicking the search button
        try:
            button = WebDriverWait(self.driver, timeout=3).until(
                EC.presence_of_element_located((By.XPATH, "//*[@value='Search']"))
            )
            self.driver.execute_script("arguments[0].click();", button)
            self.logger.log(message="Search button clicked.",
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message="Error clicking on the search button.",
                            category='ERROR', exception=e)

    def parse_table(self):
        global scrape_retries, scrape_complete
        MAX_RETRIES = 2
        row_index = 1
        retries = MAX_RETRIES

        table_rows = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_all_elements_located((By.CSS_SELECTOR, '#T01 > tbody > tr'))
        )
        # Parsing through all rows in the current page
        while row_index <= len(table_rows):
            try:
                table_row = WebDriverWait(self.driver, timeout=10).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, f'#T01 > tbody > tr:nth-child({row_index})'))
                )
                self.driver.execute_script("arguments[0].scrollIntoView();", table_row)
                self.logger.log(message=f'Parsing document {row_index} of page {self.pages_parsed + 1}.',
                                category='INFO')

                self.clear_extra_tabs()

                # Initializing tender object
                self.td = bigclass.Tenders(WEB_URL_NAME)
                self.td.data['published_date'] = fn.get_dwt()
                self.set_static_values()

                # Collecting fields that are available in table
                try:
                    self.td.data['tender_title'] = table_row.find_element(By.XPATH, './td[2]/a').text
                    self.logger.log(message='Successfully scraped tender_title field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping tender_title field.',
                                    category='ERROR', exception=e)

                try:
                    closing_date = table_row.find_element(By.XPATH, './td[7]').text
                    if closing_date:
                        self.td.data['closing_date'] = fn.format_date(closing_date, EXISTING_DATE_FORMAT)
                    self.logger.log(message='Successfully scraped closing_date field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping closing_date field.',
                                    category='ERROR', exception=e)

                try:
                    original_published_date = table_row.find_element(By.XPATH, './td[6]').text
                    if original_published_date:
                        self.td.data['original_published_date'] = fn.format_date(original_published_date, EXISTING_DATE_FORMAT)
                    self.logger.log(message='Successfully scraped original_published_date field.', category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping original_published_date field.',category='ERROR', exception=e)

                try:
                    self.td.data['authority_name'] = table_row.find_element(By.XPATH, './td[4]').text
                    self.logger.log(message='Successfully scraped authority_name field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping authority_name field.',
                                    category='ERROR', exception=e)

                try:
                    self.td.data['description'] = table_row.find_element(By.XPATH, './td[5]/img').get_attribute('title')
                    self.logger.log(message='Successfully scraped Description field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping Description field.',
                                    category='ERROR', exception=e)

                try:
                    resource_id = table_row.find_element(By.XPATH, './td[3]').text
                    self.td.data['tender_no'] = resource_id
                    self.td.data['uid'] = resource_id
                    self.logger.log(message='Successfully scraped tender_no field.',
                                    category='DEBUG')
                except:
                    self.logger.log(message='Could not scrape tender_no field.',
                                    category='WARNING')

                try:
                    self.td.data['estimated_cost'] = table_row.find_element(By.XPATH, './td[12]').text + " EUR"
                    self.logger.log(message='Successfully scraped estimated_cost field.', category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping estimated_cost field.', category='WARNING')


                try:
                    try:
                        document = table_row.find_element(By.XPATH, './td[10]/a')
                        if document:
                            self.td.data['documents'] = 'https://www.etenders.gov.ie' + document.get_attribute('href')
                            self.logger.log(message='Successfully scraped document url field.', category='DEBUG')
                    except:
                            self.td.data['documents'] = 'https://www.etenders.gov.ie' + table_row.find_element(By.XPATH, './td[2]/a').get_attribute('href')
                            self.logger.log(message='Successfully scraped tender url field.', category='DEBUG')
                except:
                    self.logger.log(message='Error scraping document field.', category='WARNING')
               
                # Opening the tender Profile page and switching to it
                
                try:
                    tender_profile_link = WebDriverWait(table_row, timeout=5).until(
                            EC.presence_of_element_located((By.XPATH, './td[2]/a'))
                        )
                    self.driver.execute_script(f"window.open('{tender_profile_link.get_attribute('href')}', '_blank');")
                    # ActionChains(self.driver).key_down(Keys.CONTROL).click(tender_profile_link).key_up(Keys.CONTROL).perform()
                    self.goto_tab(1)
                    parse_tender_profile = True
                    self.logger.log(message="Successfully opened Tender Profile page.", category='DEBUG')
                except Exception as e:
                    self.logger.log(message="Error opening Tender Profile page.",
                                    category='ERROR')

                    parse_tender_profile = False
                
                if parse_tender_profile:
                    try:
                        self.parse_tender_profile()
                        self.driver.close()
                    except Exception as e:
                            self.logger.log("Cannot parse Contractor Profile page. Moving on.", category="ERROR", exception=e)

                    self.goto_tab(0)
               
                # Cleaning and Storing Data
                self.clean_data()
                self.json_saver.update(self.td.data)
                self.logger.log(message=f'Document data added to csv.',
                                category='INFO')

                self.total_scraped += 1
                self.logger.log(
                    message=f"Documents scraped in this session: {self.total_scraped}. Current Page: {self.pages_parsed + 1}",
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

        # Moving to the next page after page has been parsed
        self.pages_parsed += 1
        self.logger.log(message=f"Pages parsed: {self.pages_parsed}",
                        category='INFO')
        if self.goto_next_page():
            scrape_retries = 1
            self.parse_table()
        else:
            scrape_complete = True

    def set_static_values(self):
        # Filling in static fields
        self.td.data['contact_person'] = "Refer Documents"
        self.td.data['tender_type'] = "Live"
        self.td.data['tender_competition'] = "Not-Specified"
        self.td.data['funding_agency'] = "Self-Funded"
        self.td.data['emd'] = "Refer Documents"
        self.td.data['regions'] = 'Western Europe, Europe'
        self.td.data['country'] = "Ireland"

    def goto_next_page(self):
        try:
            next_page_button = WebDriverWait(self.driver, timeout=5).until(
                EC.presence_of_element_located((By.ID, 'nextNav'))
            )
            if next_page_button.get_attribute('disabled') is not None:
                return False
            self.driver.execute_script("arguments[0].click();", next_page_button)
            time.sleep(1)
            return True
        except Exception as e:
            self.logger.log(message="Error locating next page button",
                            category='ERROR', exception=e)
            return False

    def goto_tab(self, n):
        self.driver.switch_to.window(self.driver.window_handles[n])

    def clear_extra_tabs(self):
        for tab in self.driver.window_handles[1:]:
            self.driver.switch_to.window(tab)
            self.driver.close()
        self.driver.switch_to.window(self.driver.window_handles[0])

    def parse_tender_profile(self):
        try:
            cpv_codes = WebDriverWait(self.driver, timeout=5).until(
                EC.presence_of_element_located((By.XPATH, '//dt[text()="CPV Codes:"]/following-sibling::dd[1]'))
                ).text
            self.td.data['cpv_codes'] = re.findall(r'\b\d{8}\b', cpv_codes)

            self.logger.log(message='Successfully scraped CPV codes field.',
                            category='DEBUG')
        except:
            self.logger.log(message='Could not scrape CPV codes field.',
                            category='WARNING')

        try:
            contact_person = self.driver.find_element(By.XPATH, '//dt[text()="Contact Point:"]/following-sibling::dd[1]')
            if contact_person:
                self.td.data['contact_person'] = contact_person.text
                self.logger.log(message='Successfully scraped Contact person field.',
                            category='DEBUG')
        except:
            self.logger.log(message='Could not scrape contact person field.',
                            category='WARNING')

        try:
            contractor_profile_link = self.driver.find_element(By.XPATH, '//dt[text()="Name of Contracting Authority:"]/following-sibling::dd[1]/a')
            self.driver.execute_script(f"window.open('{contractor_profile_link.get_attribute('href')}', '_blank');")
            # ActionChains(self.driver).key_down(Keys.CONTROL).click(contractor_profile_link).key_up(Keys.CONTROL).perform()
            self.goto_tab(2)
            parse_contractor_profile = True
            self.logger.log(message="Successfully opened Contractor Profile page.",
                                    category='DEBUG')
        except Exception as e:
            self.logger.log(message="Error opening Contractor Profile page.",
                                    category='ERROR')

            parse_contractor_profile = False

        # Parsing the Contractor Profile page with one retry
        if parse_contractor_profile:
            try:
                self.parse_contractor_profile()
                self.driver.close()
            except Exception as e:
                self.logger.log("Error parsing Contractor Profile page. Retrying again.",
                                        category="ERROR", exception=e)


            self.goto_tab(1)

    def parse_contractor_profile(self):
        street = postcode = town = country = None

        try:
            street = WebDriverWait(self.driver, timeout=5).until(
                EC.presence_of_element_located((By.XPATH, '//dd[5]'))
            ).text
            self.logger.log(message='Successfully scraped street in address field.',
                            category='DEBUG')
        except:
            self.logger.log(message='Could not scrape street in address field.',
                            category='WARNING')

        try:
            postcode = self.driver.find_element(By.XPATH, '//dd[6]').text
            self.logger.log(message='Successfully scraped postcode in address field.',
                            category='DEBUG')
        except:
            self.logger.log(message='Could not scrape postcode in address field.',
                            category='WARNING')

        try:
            town = self.driver.find_element(By.XPATH, '//dd[7]').text
            self.logger.log(message='Successfully scraped town in address field.',
                            category='DEBUG')
        except:
            self.logger.log(message='Could not scrape town/city in address field.',
                            category='WARNING')

        try:
            country = self.driver.find_element(By.XPATH, '//dd[8]').text
            self.logger.log(message='Successfully scraped country in address field.',
                            category='DEBUG')
        except:
            self.logger.log(message='Could not scrape country in address field.',
                            category='WARNING')

        self.td.data['address'] = self.form_address(street, postcode, town, country)

        try:
            self.td.data['telephone'] = self.driver.find_element(By.XPATH, '//dd[10]').text
            self.logger.log(message='Successfully scraped telephone field.',
                            category='DEBUG')
        except:
            self.logger.log(message='Could not scrape telephone field.',
                            category='WARNING')

        try:
            self.td.data['fax_number'] = self.driver.find_element(By.XPATH, '//dd[11]').text
            self.logger.log(message='Successfully scraped fax_number field.',
                            category='DEBUG')
        except:
            self.logger.log(message='Could not scrape fax_number field.',
                            category='WARNING')

        try:
            self.td.data['email'] = self.driver.find_element(By.XPATH, '//dd[9]').text
            self.logger.log(message='Successfully scraped email field.',
                            category='DEBUG')
        except:
            self.logger.log(message='Could not scrape email field.',
                            category='WARNING')

    def form_address(self, street, postcode, town, country):
        address = []
        for i in [street, postcode, town, country]:
            if i is not None:
                address.append(i)

        return ', '.join(address)

    def clean_data(self):
        # Cleaning data and additional formatting
        try:
            self.td.cleanup(filler='', translate_fields=['authority_name', 'description', 'country', 'cpv_codes', 'tender_title'])
            self.logger.log(message=f'Successfully cleaned and formatted document fields.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message=f'Error cleaning up the document fields.',
                            category='ERROR', exception=e)

    def select_date(self, date_to_select):
        day, month, year = map(int, date_to_select.split('/'))
        
        while True:
            month_year_header = self.driver.find_element(By.CLASS_NAME, "datepicker-switch").text
            
            visible_month, visible_year = month_year_header.split(' ')
            visible_year = int(visible_year)
            
            # Month mapping
            months = ["January", "February", "March", "April", "May", "June",
                    "July", "August", "September", "October", "November", "December"]
            visible_month_index = months.index(visible_month) + 1
            
            # Navigate to the correct year
            if year < visible_year:
                self.driver.find_element(By.CLASS_NAME, "prev").click()
            elif year > visible_year:
                self.driver.find_element(By.CLASS_NAME, "next").click()
            else:
                # Navigate to the correct month
                if month < visible_month_index:
                    self.driver.find_element(By.CLASS_NAME, "prev").click()
                elif month > visible_month_index:
                    self.driver.find_element(By.CLASS_NAME, "next").click()
                else:
                    break  # Correct month and year are displayed
        
        # Select the day
        days = self.driver.find_elements(By.CLASS_NAME, "day")
        for day_element in days:
            if day_element.text == str(day):
                day_element.click()
                return
        raise ValueError(f"Date {date_to_select} not found in the date picker!")

    @staticmethod
    def get_days_ago(days_ago):
        date = (datetime.today() - timedelta(days=days_ago)).date()
        return date.strftime('%d/%m/%Y')

if __name__ == '__main__':
    try:
        Scraper()
    except Exception as e:
        logger.log(message="Error while running script.",
                   category='ERROR', exception=e)
