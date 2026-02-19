import time
import warnings
import logging
import re
from deep_translator import GoogleTranslator
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from datetime import date, datetime, timedelta
from dateutil.relativedelta import relativedelta
from bidsinfoglobal import bigclass, functions as fn, output_json, logs, config


URL = "https://contractaciopublica.cat/ca/cerca-avancada?page=0&inclourePublicacionsPlacsp=true&tipusExpedient=1&sortField=dataUltimaPublicacio&sortOrder=desc"
WEB_URL_NAME = "contracat_es"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = "%m/%d/%Y %H:%M"
CLOSING_DATE_FORMAT = "%m/%d/%Y %H:%M:%S"
START_DAYS_AGO = 1
END_DAYS_AGO = 0
START_PAGE = 1



scrape_complete = False
scrape_retries = 1
date_matched_retry = 100000 # if not any threshold match after 'date_matched_retry' script auto end
golbal_break = False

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

        self.logger.log(f"Starting data fetching between dates {self.date_after_n_days(START_DAYS_AGO,'%m/%d/%Y %H:%M')} to {self.date_after_n_days(END_DAYS_AGO,'%m/%d/%Y %H:%M')}.",
                        category='INFO')
        self.json_saver = output_json.DataSaver(SCRIPT_NAME, fields=config.TD_FIELDS)

        self.main()

        # Save any unsaved data to json
        self.json_saver.save_to_json()
        self.logger.log(f"All data stored as JSON. SCRAPED {self.total_scraped} documents.",
                        category='INFO')

    def main(self, start_page=START_PAGE):
        global scrape_retries,golbal_break
        try:
            # Setting up the chromedriver
            try:
                self.driver = fn.init_chrome_driver(options_list=['--headless', '--disable-gpu',
            '--no-sandbox','--disable-dev-shm-usage'])#'--headless','--ignore-certificate-errors','--allow-running-insecure-content','--disable-web-security','--log-level=3' ## when script final make it headless
                self.driver.maximize_window()
                self.logger.log(message=f"Initialized chromedriver.",
                                category='INFO')
            except Exception as e:
                scrape_retries -= 1
                self.logger.log(message="Chromedriver could not be initialized. TERMINATING SCRIPT.",
                                category='CRITICAL', exception=e)

            # Loading website
            try:
                if golbal_break == True:
                    self.logger.log(message='Fatched Data within the Published Date',
                                category='INFO')
                    self.driver.quit()
                    return
                fn.load_page(self.driver, url=URL)
                self.logger.log(message=f"Webpage loaded successfully.",
                                category='INFO')
            except Exception as e:
                scrape_retries -= 1
                self.logger.log(message="Page could not be loaded. TERMINATING SCRIPT.",
                                category='CRITICAL', exception=e)

            self.search_setup()
            time.sleep(5)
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
    
    def search_setup(self):
        # Setting state to 'published'
        try:
            click_languages = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "(//li[@class='nav-item p-2 dropdown'])[2]"))
            )
            self.driver.execute_script("arguments[0].click();", click_languages)
            self.logger.log(message="click on languages.",category="INFO")

            select_english = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//a[normalize-space()='English']"))
            )
            self.driver.execute_script("arguments[0].click();", select_english)
            self.logger.log(message="select a English language.",category="INFO")
            time.sleep(6)

            future_alert = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//label[normalize-space()='Future alert']"))
            )
            self.driver.execute_script("arguments[0].click();", future_alert)
            self.logger.log(message="click on Future alert.",category="INFO")

            preliminary_market_consultation = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//label[normalize-space()='Preliminary market consultation']"))
            )
            self.driver.execute_script("arguments[0].click();", preliminary_market_consultation)
            self.logger.log(message="click on Preliminary market consultation.",category="INFO")


            previous_announcement = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//label[normalize-space()='Prior announcement']"))
            )
            self.driver.execute_script("arguments[0].click();", previous_announcement)
            self.logger.log(message="click on Previous announcement.",category="INFO")

            tender_announcement_on_time = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//label[normalize-space()='Tender announcements within deadline date']"))
            )
            self.driver.execute_script("arguments[0].click();", tender_announcement_on_time)
            self.logger.log(message="click on Tender announcement on time.",category="INFO")


            apply_button = WebDriverWait(self.driver, timeout=3).until(
                EC.presence_of_element_located((By.XPATH, "(//button[normalize-space()='Apply filters'])[2]"))
            )
            self.driver.execute_script("arguments[0].click();", apply_button)
            self.logger.log(message="click on Apply Filters.",category="INFO")
            time.sleep(2)

        except Exception as e:
            self.logger.log(message="Advance search faild",
                            category='ERROR', exception=e)
              
    def parse_table(self):
        global scrape_retries, scrape_complete,golbal_break
        MAX_RETRIES = 2
        row_index = 0
        retries = MAX_RETRIES
        time.sleep(3)
        table_rows = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_all_elements_located((By.XPATH, "//div[@id='resultats-cerca-avancada']/app-resultats-cerca-avancada/div"))
        )[1:]

        # Parsing through all rows in the current page
        while row_index < len(table_rows):
            if golbal_break == True:
                self.logger.log(message='Fatched Data within the Published Date',
                            category='INFO')
                return
            try:
                # Initializing tender object
                self.td = bigclass.Tenders(WEB_URL_NAME)
                self.td.data['published_date'] = fn.get_dwt()
                self.set_static_values()

                date_in_range = False

                details_page = self.tander_details_page(row=table_rows[row_index])

                '''change the below code to based on main page and the details page data available'''

                date_in_range = self.parse_date()
                if date_in_range:
                    try:
                        self.td.data['tender_no'] =  self.driver.find_element(By.XPATH, "//span[normalize-space()='Expedient code:']/following-sibling::span").text.strip()
                        self.logger.log(message='Successfully scraped tender_no field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.td.data['tender_no'] = "Refer to Documents"
                        self.logger.log(message='The tender_no field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')                       

                    try:
                        self.td.data['uid'] =  self.driver.find_element(By.XPATH, "//span[normalize-space()='Expedient code:']/following-sibling::span").text.strip()
                        self.logger.log(message='Successfully scraped uid field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.td.data['uid'] = "Refer to Documents"
                        self.logger.log(message='The uid field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')     

                    try:
                        procurement_entity_further_information = WebDriverWait(self.driver, timeout=10).until(
                            EC.presence_of_element_located((By.XPATH, "(//button[normalize-space()='Further information'])[1]"))
                        )
                        self.driver.execute_script("arguments[0].click();", procurement_entity_further_information)
                        self.logger.log(message="click on  Procurement entity Further information.",category="DEBUG")
                    except Exception as e:
                        self.logger.log(message="Something wrong click on  Procurement entity Further information",
                            category='ERROR', exception=e)  

                    if procurement_entity_further_information:           
                        try:
                            address = self.driver.find_element(By.XPATH, "//span[normalize-space()='Locality:']/parent::div/following-sibling::div").text.strip()
                            self.td.data['address'] = f"{address} Spain" 
                            self.logger.log(message='Successfully scraped address field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.td.data['address'] = "Refer to Documents"
                            self.logger.log(message='The address field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')
                            
                        try:
                            self.td.data['telephone'] = self.driver.find_element(By.XPATH, "(//span[normalize-space()='Telephone:']/parent::div/following-sibling::div)[1]").text.strip()
                            self.logger.log(message='Successfully scraped telephone field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.td.data['telephone'] = "Refer to Documents"
                            self.logger.log(message='The telephone field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')  
                            
                        try:
                            self.td.data['fax_number'] = self.driver.find_element(By.XPATH, "//span[normalize-space()='Fax:']/parent::div/following-sibling::div").text.strip()
                            self.logger.log(message='Successfully scraped fax_number field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.td.data['fax_number'] = "Refer to Documents"
                            self.logger.log(message='The fax_number field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')   
                                            
                        try:
                            email = self.driver.find_element(By.XPATH, "(//span[normalize-space(text())='Email address:']/ancestor::div[contains(@class, 'row')]//a[starts-with(@href, 'mailto:')])[1]").text.strip()
                            if email and fn.is_valid_email(email):
                                self.td.data['email'] = email
                            else:
                                self.td.data['email'] = 'Refer Documents'
                            self.logger.log(message='Successfully scraped email field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.td.data['email'] = "Refer to Documents"
                            self.logger.log(message='The email field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')

                        try:
                            contact_person_tag1 = self.driver.find_element(By.XPATH, "(//span[normalize-space(.)='Name:']/ancestor::div[contains(@class, 'row')]//div[contains(@class, 'col-md-8')]/span)[1]").text.strip()
                            contact_person_tag2 = self.driver.find_element(By.XPATH, "(//span[normalize-space(.)='Name:']/ancestor::div[contains(@class, 'row')]//div[contains(@class, 'col-md-8')]/span)[2]").text.strip()
                            self.td.data['contact_person'] = f"{contact_person_tag1} {contact_person_tag2}"
                            self.logger.log(message='Successfully scraped contact_person field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.td.data['contact_person'] = "Refer to Documents"
                            self.logger.log(message='The contact_person field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')                           
                        
                        try:
                            closing_date = self.driver.find_element(By.XPATH, "//span[normalize-space(text())='Deadline for the presentation of offers:']/ancestor::div[contains(@class,'row')]//div[contains(@class,'col-md-8')]").text.strip()
                            self.td.data['closing_date'] = fn.format_date(closing_date, CLOSING_DATE_FORMAT)
                            self.logger.log(message='Successfully scraped closing_date field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.td.data['closing_date'] = fn.date_after_n_months(6,fn.get_dwt()) 
                            self.logger.log(message='The closing_date field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')
                            
                        try:
                            self.td.data['estimated_cost'] = self.driver.find_element(By.XPATH, "//span[normalize-space(text())='Estimated value of contract:']/ancestor::div[contains(@class,'row')]//div[contains(@class,'col-md-8')]").text.strip()
                            self.logger.log(message='Successfully scraped emestimated_cost field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.td.data['estimated_cost'] = "Refer to Documents"
                            self.logger.log(message='The estimated_cost field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')   
                    
                    self.driver.execute_script("window.scrollBy(0, 700);")    
                    try:
                        subject_further_information = WebDriverWait(self.driver, timeout=10).until(
                            EC.presence_of_element_located((By.XPATH, "(//button[normalize-space()='Further information'])[1]"))
                        )
                        
                        self.driver.execute_script("arguments[0].click();", subject_further_information)
                        self.logger.log(message="click on  Subject Further information.",category="DEBUG")
                    except Exception as e:
                        self.logger.log(message="Something wrong click on  Subject Further information",
                            category='ERROR', exception=e) 

                    if subject_further_information:
                        try:
                            self.td.data['authority_name'] = self.driver.find_element(By.XPATH, "//span[normalize-space(text())='Denomination:']/ancestor::div[contains(@class,'row')]//div[contains(@class,'col-md-8')]").text.strip()
                            self.logger.log(message='Successfully scraped authority_name field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.td.data['authority_name'] = "Refer to Documents"
                            self.logger.log(message='The authority_name field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')                       

                        self.clear_extra_tabs()
                        try:
                            self.td.data['tender_title'] = table_rows[row_index].find_element(By.XPATH, "./div/a").text.strip()
                            self.logger.log(message='Successfully scraped tender_title field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='Error scraping tender_title field.',
                                        category='ERROR', exception=e)

                        try:
                            self.td.data['description'] = table_rows[row_index].find_element(By.XPATH, "./div/div[2]/div[1]").text.strip()
                            self.logger.log(message='Successfully scraped description field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='Error scraping description field.',
                                            category='ERROR', exception=e)    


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
                self.clear_extra_tabs()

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
            self.parse_table()
            scrape_retries = 1
        else:
            scrape_complete = True

    def goto_next_page(self):
        try:
            next_page_button = WebDriverWait(self.driver, timeout=5).until(
                EC.presence_of_element_located((By.XPATH, "//a[normalize-space()='Next']"))
            )
            self.driver.execute_script("arguments[0].click();", next_page_button)
            return True
        except:
            return False
        
    def parse_date(self,row=None):
        global date_matched_retry, golbal_break
        try:
            published_date = WebDriverWait(self.driver, timeout=5).until(
                    EC.presence_of_element_located((By.XPATH, "//span[normalize-space(text())='Publication date of the announcement:']/ancestor::div[contains(@class,'row')]//div[contains(@class,'col-md-8')]"))
                ).text.strip()
            published_date = fn.format_date(published_date, EXISTING_DATE_FORMAT)
            in_range = fn.is_date_within_threshold(published_date, START_DAYS_AGO, END_DAYS_AGO)
            if in_range == -1 and date_matched_retry > 100:
                date_matched_retry = 100
                date_matched_retry -= 1
                if  date_matched_retry <= 0:
                    golbal_break = True
                self.logger.log(message=f"Published Date '{published_date}' is not within the given threshold, out of date matched count is: {date_matched_retry}")
                return False
            elif in_range != 0:
                self.logger.log(message=f"Published Date '{published_date}' is not within the given threshold")#, out of date matched count is: {date_matched_retry}")
                date_matched_retry -= 1
                if  date_matched_retry <= 0:
                    golbal_break = True

                return False

            self.td.data['original_published_date'] = published_date
            self.logger.log(message='Successfully scraped published_date field.',
                            category='DEBUG')
            return True
        except:
            self.logger.log(message='Could not scrape original_published_date field.',
                            category='WARNING')
            return False
            
    def tander_details_page(self, row=None, retries=2):
        try:
            # Wait for the <a> tag directly
            link_element = WebDriverWait(row, timeout=5).until(
                EC.presence_of_element_located((By.XPATH, "./div/a[1]"))
            )

            document_link = link_element.get_attribute('href')
            self.td.data['documents'] = document_link
            # Use ActionChains to Ctrl+Click (open in new tab)
            ActionChains(self.driver)\
                .key_down(Keys.CONTROL)\
                .click(link_element)\
                .key_up(Keys.CONTROL)\
                .perform()

            # Switch to the newly opened tab
            self.goto_tab(1)
            time.sleep(3)
            return True

        except Exception as e:
            if retries == 0:
                self.logger.log(
                    message="Ran out of retries. Tender details page isn't loading. TERMINATING SCRIPT.",
                    category='CRITICAL', exception=e)
                self.clear_extra_tabs()
                return False
            else:
                self.logger.log(
                    message=f"Error occurred while parsing tender details page. Retrying... Retries left: {retries}",
                    category='ERROR', exception=e)
                retries -= 1
                time.sleep(2)
                self.clear_extra_tabs()
                return self.tander_details_page(row=row, retries=retries)
                
    def set_static_values(self):
        # Filling in static fields
        self.td.data['tender_type'] = "Live"
        self.td.data['tender_competition'] = "Not-Specified"
        self.td.data['country'] = "Spain"
        self.td.data['emd'] = "Refer Documents"
        self.td.data['regions'] = "Southern Europe, Europe"
        self.td.data['funding_agency'] = "Self-Funded"

    def clean_data(self):
        # Cleaning data and additional formatting
        try:
            self.td.cleanup(filler='', translate_fields=['tender_title', 'description', 'address', 'contact_person']) #'tender_title','description'
            self.logger.log(message=f'Successfully cleaned and formatted document fields.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message=f'Error cleaning up the document fields.',
                            category='ERROR', exception=e)
            
    def goto_tab(self, n):
        self.driver.switch_to.window(self.driver.window_handles[n])

    def clear_extra_tabs(self):
        for tab in self.driver.window_handles[1:]:
            self.driver.switch_to.window(tab)
            self.driver.close()
        self.driver.switch_to.window(self.driver.window_handles[0])

    def date_after_n_days(self,_n_days: int, date_str: str):
        today = datetime.now()
        previous_date = today - timedelta(days=_n_days)
        formatted_date = previous_date.strftime(date_str) # Format the date as given date_str
        return formatted_date
    
    def extract_mobile_numbers(self,input_string):
        # Updated regex to match mobile and landline numbers
        phone_number_pattern = r"\+?\d{1,2}[-\s]?\d{10}|\d{3}[-\s]?\d{4}[-\s]?\d{4}|\d{5}[-\s]?\d{5}"
        
        # Find all matches
        matches = re.findall(phone_number_pattern, input_string)
        
        # Normalize numbers by removing hyphens and spaces
        normalized_numbers = [re.sub(r"[-\s]", "", num) for num in matches]
        
        # Return as a comma-separated string
        return ",".join(normalized_numbers)


class CA_Scraper:
    def __init__(self):
        self.total_scraped = 0
        self.pages_parsed = 0
        self.logger = logger

        # Ignoring all warnings from modules
        warnings.filterwarnings("ignore", category=FutureWarning)

        # Suppress all logs below ERROR level
        logging.basicConfig(level=logging.ERROR)

        self.logger.log(f"Starting data fetching between dates {self.date_after_n_days(START_DAYS_AGO,'%d/%m/%Y %H:%M')} to {self.date_after_n_days(END_DAYS_AGO,'%d/%m/%Y %H:%M')}.",
                        category='INFO')
        self.json_saver = output_json.DataSaver(SCRIPT_NAME, fields=config.CA_FIELDS)

        self.main()

        # Save any unsaved data to json
        self.json_saver.save_to_json()
        self.logger.log(f"All data stored as JSON. SCRAPED {self.total_scraped} documents.",
                        category='INFO')

    def main(self, start_page=START_PAGE):
        global scrape_retries,golbal_break
        try:
            # Setting up the chromedriver
            try:
                self.driver = fn.init_chrome_driver(options_list=['--headless', '--disable-gpu',
            '--no-sandbox','--disable-dev-shm-usage'])#'--headless','--ignore-certificate-errors','--allow-running-insecure-content','--disable-web-security','--log-level=3' ## when script final make it headless
                self.driver.maximize_window()
                self.logger.log(message=f"Initialized chromedriver.",
                                category='INFO')
            except Exception as e:
                scrape_retries -= 1
                self.logger.log(message="Chromedriver could not be initialized. TERMINATING SCRIPT.",
                                category='CRITICAL', exception=e)

            # Loading website
            try:
                if golbal_break == True:
                    self.logger.log(message='Fatched Data within the Published Date',
                                category='INFO')
                    self.driver.quit()
                    return
                fn.load_page(self.driver, url=URL)
                self.logger.log(message=f"Webpage loaded successfully.",
                                category='INFO')
            except Exception as e:
                scrape_retries -= 1
                self.logger.log(message="Page could not be loaded. TERMINATING SCRIPT.",
                                category='CRITICAL', exception=e)

            self.search_setup()
            time.sleep(5)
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
    
    def search_setup(self):
        try:
            click_languages = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "(//li[@class='nav-item p-2 dropdown'])[2]"))
            )
            self.driver.execute_script("arguments[0].click();", click_languages)
            self.logger.log(message="click on languages.",category="INFO")

            select_english = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//a[normalize-space()='English']"))
            )
            self.driver.execute_script("arguments[0].click();", select_english)
            self.logger.log(message="select a English language.",category="INFO")
            time.sleep(10)

            award_click = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//label[normalize-space()='Adjudication']"))
            )
            self.driver.execute_script("arguments[0].click();", award_click)
            self.logger.log(message="click on Award.",category="INFO")

            apply_button = WebDriverWait(self.driver, timeout=3).until(
                EC.presence_of_element_located((By.XPATH, "(//button[normalize-space()='Apply filters'])[2]"))
            )
            self.driver.execute_script("arguments[0].click();", apply_button)
            self.logger.log(message="click on Apply Filters.",category="INFO")
            time.sleep(2)

        except Exception as e:
            self.logger.log(message="Advance search faild",
                            category='ERROR', exception=e)
                
    def parse_table(self):
        global scrape_retries, scrape_complete,golbal_break
        MAX_RETRIES = 2
        row_index = 0
        retries = MAX_RETRIES
        time.sleep(3)
        table_rows = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_all_elements_located((By.XPATH, "//div[@id='resultats-cerca-avancada']/app-resultats-cerca-avancada/div"))
        )[1:]

        # Parsing through all rows in the current page
        while row_index < len(table_rows):
            if golbal_break == True:
                self.logger.log(message='Fatched Data within the Published Date',
                            category='INFO')
                return
            try:
                # Initializing tender object
                self.ca = bigclass.ContractAwards(WEB_URL_NAME)
                self.ca.data['awards_published_date'] = fn.get_dwt()
                self.set_static_values()

                date_in_range = False

                details_page = self.tander_details_page(row=table_rows[row_index])

                '''change the below code to based on main page and the details page data available'''
                # time.sleep(2)

                date_in_range = self.parse_date()
                if date_in_range:
                    try:
                        self.ca.data['tender_notice_no'] = self.driver.find_element(By.XPATH, "//span[normalize-space()='Expedient code:']/following-sibling::span").text.strip()
                        self.logger.log(message='Successfully scraped tender_notice_no field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.ca.data['tender_notice_no'] = "Refer to Documents"
                        self.logger.log(message='The tender_notice_no field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')  
                    
                    try:
                        self.ca.data['uid'] =  self.driver.find_element(By.XPATH, "//span[normalize-space()='Expedient code:']/following-sibling::span").text.strip()
                        self.logger.log(message='Successfully scraped uid field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.ca.data['uid'] = "Refer to Documents"
                        self.logger.log(message='The uid field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING') 
                    
                    try:
                        procurement_entity_further_information = WebDriverWait(self.driver, timeout=10).until(
                            EC.presence_of_element_located((By.XPATH, "(//button[normalize-space()='Further information'])[1]"))
                        )
                        self.driver.execute_script("arguments[0].click();", procurement_entity_further_information)
                        self.logger.log(message="click on  Procurement entity Further information.",category="DEBUG")
                    except Exception as e:
                        self.logger.log(message="Something wrong click on  Procurement entity Further information",
                            category='ERROR', exception=e) 
                    time.sleep(5)
                    if procurement_entity_further_information:         
                        try:
                            org_address = self.driver.find_element(By.XPATH, "//span[normalize-space()='Locality:']/parent::div/following-sibling::div").text.strip()
                            self.ca.data['org_address'] = f"{org_address} Spain"  # if add anything add here + str
                            self.logger.log(message='Successfully scraped org_address field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.ca.data['org_address'] = "Refer to Documents"
                            self.logger.log(message='The org_address field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING') 
                            
                        try:
                            self.ca.data['telephone_no'] = self.driver.find_element(By.XPATH, "(//span[normalize-space()='Telephone:']/parent::div/following-sibling::div)[1]").text.strip()
                            self.logger.log(message='Successfully scraped telephone_no field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.ca.data['telephone_no'] = "Refer to Documents"
                            self.logger.log(message='The telephone_no field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')  
                            
                        try:
                            self.ca.data['fax_number'] = self.driver.find_element(By.XPATH, "//span[normalize-space()='Fax:']/parent::div/following-sibling::div").text.strip()
                            self.logger.log(message='Successfully scraped fax_number field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.ca.data['fax_number'] = "Refer to Documents"
                            self.logger.log(message='The fax_number field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')  
                    
                        try:
                            email = self.driver.find_element(By.XPATH, "(//span[normalize-space(text())='Email address:']/ancestor::div[contains(@class, 'row')]//a[starts-with(@href, 'mailto:')])[1]").text.strip()
                            if email and fn.is_valid_email(email):
                                self.ca.data['email'] = email
                            else:
                                self.ca.data['email'] = 'Refer Documents'
                            self.logger.log(message='Successfully scraped email field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.ca.data['email'] = "Refer to Documents"
                            self.logger.log(message='The email field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')

                        try:
                            contact_person_tag1 = self.driver.find_element(By.XPATH, "(//span[normalize-space(.)='Name:']/ancestor::div[contains(@class, 'row')]//div[contains(@class, 'col-md-8')]/span)[1]").text.strip()
                            contact_person_tag2 = self.driver.find_element(By.XPATH, "(//span[normalize-space(.)='Name:']/ancestor::div[contains(@class, 'row')]//div[contains(@class, 'col-md-8')]/span)[2]").text.strip()
                            self.ca.data['contact_person'] = f"{contact_person_tag1} {contact_person_tag2}"
                            self.logger.log(message='Successfully scraped contact_person field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.ca.data['contact_person'] = "Refer to Documents"
                            self.logger.log(message='The contact_person field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')                        
                            
                    self.driver.execute_script("window.scrollBy(0, 700);")    
                    try:
                        subject_further_information = WebDriverWait(self.driver, timeout=10).until(
                            EC.presence_of_element_located((By.XPATH, "(//button[normalize-space()='Further information'])[1]"))
                        )
                        
                        self.driver.execute_script("arguments[0].click();", subject_further_information)
                        self.logger.log(message="click on  Subject Further information.",category="DEBUG")
                    except Exception as e:
                        self.logger.log(message="Something wrong click on  Subject Further information",
                            category='ERROR', exception=e) 
                    time.sleep(4)
                    if subject_further_information:         
                        try:
                            award_company  = self.driver.find_element(By.XPATH, "//div[@class='row']//div[normalize-space(span)='Denomination']/following-sibling::div").text.strip()
                            amount = self.driver.find_element(By.XPATH, "//div[@class='row']//div[normalize-space(span)='Value of the contract awarded (including VAT):']/following-sibling::div").text.strip()
                            award_date = self.driver.find_element(By.XPATH, "//div[@class='row']//div[normalize-space(span)='Award date:']/following-sibling::div").text.strip()
                            self.ca.data['contractor_details'] = f"{award_company} {amount} {award_date}"
                            self.logger.log(message='Successfully scraped contractor_details field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.ca.data['contractor_details'] = "Refer to Documents"
                            self.logger.log(message='The contractor_details field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')

                        self.clear_extra_tabs()  

                        try:
                            self.ca.data['title'] = table_rows[row_index].find_element(By.XPATH, "./div/a").text.strip()
                            self.logger.log(message='Successfully scraped title field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='Error scraping title field.',
                                            category='ERROR', exception=e) 

                        try:
                            self.ca.data['description'] = table_rows[row_index].find_element(By.XPATH, "./div/div[2]/div[1]").text.strip()
                            self.logger.log(message='Successfully scraped description field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='Error scraping description field.',
                                            category='ERROR', exception=e)     
                        

                    # Cleaning and Storing Data
                    self.clean_data()
                    self.json_saver.update(self.ca.data)
                    self.logger.log(message=f'Document data added to csv.',
                                    category='INFO')

                    self.total_scraped += 1
                    self.logger.log(
                        message=f"Documents scraped in this session: {self.total_scraped}. Current Page: {self.pages_parsed + 1}",
                        category='INFO')
                
                row_index += 1
                retries = MAX_RETRIES
                # self.clear_extra_tabs()

                # try:
                #     scrol_down = self.driver.execute_script("window.scrollBy(0, 100);")
                #     self.logger.log(message=f'Page Scroll Down to 55px',
                #             category='INFO')
                #     time.sleep(1)
                # except:
                #     pass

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
            self.parse_table()
            scrape_retries = 1
        else:
            scrape_complete = True

    def goto_next_page(self):
        try:
            next_page_button = WebDriverWait(self.driver, timeout=5).until(
                EC.presence_of_element_located((By.XPATH, "//a[normalize-space()='Next']"))
            )
            self.driver.execute_script("arguments[0].click();", next_page_button)
            return True
        except:
            return False
        
    def parse_date(self,row=None):
        global date_matched_retry, golbal_break
        try:
            published_date = WebDriverWait(self.driver, timeout=5).until(
                    EC.presence_of_element_located((By.XPATH, "//span[normalize-space(text())='Publication date of the announcement:']/ancestor::div[contains(@class,'row')]//div[contains(@class,'col-md-8')]"))
                ).text.strip()
            published_date = fn.format_date(published_date, EXISTING_DATE_FORMAT)
            in_range = fn.is_date_within_threshold(published_date, START_DAYS_AGO, END_DAYS_AGO)
            if in_range == -1 and date_matched_retry > 100:
                date_matched_retry = 100
                date_matched_retry -= 1
                if  date_matched_retry <= 0:
                    golbal_break = True
                self.logger.log(message=f"original_awards_publish_date '{published_date}' is not within the given threshold, out of date matched count is: {date_matched_retry}")
                return False
            elif in_range != 0:
                self.logger.log(message=f"original_awards_publish_date '{published_date}' is not within the given threshold")#, out of date matched count is: {date_matched_retry}")
                date_matched_retry -= 1
                if  date_matched_retry <= 0:
                    golbal_break = True

                return False

            self.ca.data['original_awards_publish_date'] = published_date
            self.logger.log(message='Successfully scraped published_date field.',
                            category='DEBUG')
            return True
        except Exception as e:
            print("Error", e)
            self.logger.log(message='Could not scrape original_awards_publish_date field.',
                            category='WARNING')
            return False
            
    def tander_details_page(self, row=None, retries=2):
        try:
            # Wait for the <a> tag directly
            link_element = WebDriverWait(row, timeout=5).until(
                EC.presence_of_element_located((By.XPATH, "./div/a[1]"))
            )
            document_link = link_element.get_attribute('href')
            self.ca.data['documents'] = document_link
            # Use ActionChains to Ctrl+Click (open in new tab)
            ActionChains(self.driver)\
                .key_down(Keys.CONTROL)\
                .click(link_element)\
                .key_up(Keys.CONTROL)\
                .perform()

            # Switch to the newly opened tab
            self.goto_tab(1)
            time.sleep(3)
            return True

        except Exception as e:
            if retries == 0:
                self.logger.log(
                    message="Ran out of retries. Tender details page isn't loading. TERMINATING SCRIPT.",
                    category='CRITICAL', exception=e)
                self.clear_extra_tabs()
                return False
            else:
                self.logger.log(
                    message=f"Error occurred while parsing tender details page. Retrying... Retries left: {retries}",
                    category='ERROR', exception=e)
                retries -= 1
                time.sleep(2)
                self.clear_extra_tabs()
                return self.tander_details_page(row=row, retries=retries)
                
    def set_static_values(self):
        # Filling in static fields
        self.ca.data['big_ref_no'] = "Refer Documents"
        self.ca.data['project_location'] = "Spain"
        self.ca.data['cpv_codes'] = "Refer Documents"
        self.ca.data['regions'] = "Southern Europe, Europe"
        self.ca.data['funding_agency'] = "Self-Funded"

    def clean_data(self):
        # Cleaning data and additional formatting
        try:
            self.ca.cleanup(filler='', translate_fields=['title', 'description','org_address', 'org_name', 'contact_person', 'contractor_details']) #'title','description'
            self.logger.log(message=f'Successfully cleaned and formatted document fields.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message=f'Error cleaning up the document fields.',
                            category='ERROR', exception=e)
            
    def goto_tab(self, n):
        self.driver.switch_to.window(self.driver.window_handles[n])

    def clear_extra_tabs(self):
        for tab in self.driver.window_handles[1:]:
            self.driver.switch_to.window(tab)
            self.driver.close()
        self.driver.switch_to.window(self.driver.window_handles[0])

    def date_after_n_days(self,_n_days: int, date_str: str):
        today = datetime.now()
        previous_date = today - timedelta(days=_n_days)
        formatted_date = previous_date.strftime(date_str) # Format the date as given date_str
        return formatted_date




if __name__ == '__main__':
    try:
        Scraper()
        SCRIPT_NAME = "CA_" + WEB_URL_NAME
        golbal_break = False
        date_matched_retry = 100
        URL = URL
        CA_Scraper()
    except Exception as e:
        logger.log(message="Error while running script.",
                   category='ERROR', exception=e)