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


URL = "https://a856-cityrecord.nyc.gov/Section"
WEB_URL_NAME = "nycgov_us"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = "%m/%d/%Y"
CLOSING_DATE_FORMAT = "%m/%d/%Y %I:%M %p"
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

        self.logger.log(f"Starting data fetching between dates {self.date_after_n_days(START_DAYS_AGO,'%m/%d/%Y')} to {self.date_after_n_days(END_DAYS_AGO,'%d/%m/%Y')}.",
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
        try:
            procurement_click = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//a[normalize-space()='Procurement' and @class='procurement']"))
            ).click()
            self.logger.log(message="click on Procurement.",category="INFO")
            time.sleep(2)

            filter_click = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//button[normalize-space()='Filter']"))
            ).click()
            self.logger.log(message="click on Filter.",category="INFO")

            # search_only = WebDriverWait(self.driver, timeout=10).until(
            #     EC.presence_of_element_located((By.XPATH, "(//label[normalize-space()='Yes'])[2]"))
            # ).click()
            # self.logger.log(message="click on Click on Search only current ads (Yes).",category="INFO")
            
            click_on_notice_type = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//label[normalize-space()='Notice Type:']/following-sibling::div"))
            ).click()
            self.logger.log(message="click on Notice type.",category="INFO")

            click_on_solicitation = WebDriverWait(self.driver, timeout=3).until(
                EC.presence_of_element_located((By.XPATH, "//option[normalize-space()='Solicitation']"))
            ).click()
            self.logger.log(message="click on Click on Solicitation.",category="INFO")
            
            submit_button = WebDriverWait(self.driver, timeout=3).until(
                EC.presence_of_element_located((By.XPATH, "//button[normalize-space()='Submit']"))
            ).click()
            self.logger.log(message="click on submit button.",category="INFO")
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
            EC.presence_of_all_elements_located((By.XPATH, "//div[@class='notice-container']"))
        )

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
                '''change the below code to based on main page and the details page data available'''

                date_in_range = self.parse_date(row=table_rows[row_index])
                if date_in_range:
                    try:
                        self.td.data['tender_title'] = table_rows[row_index].find_element(By.XPATH,"./h1/a").text.strip()
                        self.logger.log(message='Successfully scraped tender_title field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping tender_title field.',
                                        category='ERROR', exception=e)                    
                        
                    try:
                        self.td.data['description'] = table_rows[row_index].find_element(By.XPATH,"./h1/a").text.strip()
                        self.logger.log(message='Successfully scraped description field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping description field.',
                                        category='ERROR', exception=e)                    

                    details_page = self.tander_details_page(row=table_rows[row_index])
                    if details_page:
                        try:
                            authority_name_tag1= WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "//label[normalize-space()='Agency Name']/preceding-sibling::div"))).text.strip()
                            authority_name_tag2= WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "//label[normalize-space()='Agency Division']/preceding-sibling::div"))).text.strip()
                            self.td.data['authority_name'] = f"{authority_name_tag1} {authority_name_tag2}" 
                            self.logger.log(message='Successfully scraped authority_name field.',
                                            category='DEBUG')
                        except Exception as e:
                            try:
                                authority_name_tag1= WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "//label[normalize-space()='Agency Name']/preceding-sibling::div"))).text.strip()
                                self.td.data['authority_name'] = f"{authority_name_tag1}"
                                self.logger.log(message='Successfully scraped authority_name field.',
                                            category='DEBUG')
                            except Exception as e:
                                self.logger.log(message='Error scraping authority_name field.',
                                            category='ERROR', exception=e)
                            
                        try:
                            address = self.driver.find_element(By.XPATH, "//label[normalize-space()='Request Address']/preceding-sibling::div").text.strip()
                            self.td.data['address'] = f"{address} United States"  # if add anything add here + str
                            self.logger.log(message='Successfully scraped address field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.td.data['address'] = "Refer to Documents"
                            self.logger.log(message='The address field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')
                            
                        try:
                            telephone_tag = self.driver.find_element(By.XPATH, "//label[normalize-space()='Contact Information']/preceding-sibling::div").text.strip()
                            telephone = self.extract_phone_numbers(telephone_tag)
                            self.td.data['telephone'] = telephone
                            self.logger.log(message='Successfully scraped telephone field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.td.data['telephone'] = "Refer to Documents"
                            self.logger.log(message='The telephone field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')     
                                            
                        try:
                            email = self.driver.find_element(By.XPATH, "//label[normalize-space()='Contact Information']/preceding-sibling::div").text.strip()
                            email = self.extract_email(email)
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
                            Contract_tag = self.driver.find_element(By.XPATH, "//label[normalize-space()='Contact Information']/preceding-sibling::div").text.strip()
                            contact_person = self.extract_contact_person(Contract_tag)
                            self.td.data['contact_person'] = contact_person
                            self.logger.log(message='Successfully scraped contact_person field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.td.data['contact_person'] = "Refer to Documents"
                            self.logger.log(message='The contact_person field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')                          

                        try:
                            tender_no_tag =  self.driver.find_element(By.XPATH, "//label[normalize-space()='PIN - Due Date']/preceding-sibling::div").text.strip()
                            tender_no = self.extract_tender_no(tender_no_tag)
                            self.td.data['tender_no'] = tender_no
                            self.logger.log(message='Successfully scraped tender_no field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='Error scraping tender_no field.',
                                            category='ERROR', exception=e)      
                        
                        try:
                            uid_tag =  self.driver.find_element(By.XPATH, "//label[normalize-space()='PIN - Due Date']/preceding-sibling::div").text.strip()
                            uid = self.extract_tender_no(uid_tag)
                            self.td.data['uid'] = uid
                            self.logger.log(message='Successfully scraped uid field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='Error scraping uid field.',
                                            category='ERROR', exception=e)


                        try:
                            closing_date = self.driver.find_element(By.XPATH, "//label[normalize-space()='PIN - Due Date']/preceding-sibling::div").text.strip()
                            closing_date = self.extract_due_datetime(closing_date)
                            self.td.data['closing_date'] = fn.format_date(closing_date, CLOSING_DATE_FORMAT)
                            self.logger.log(message='Successfully scraped closing_date field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.td.data['closing_date'] = fn.date_after_n_months(6,fn.get_dwt()) #Use only if mentioned in the document
                            self.logger.log(message='Error scraping closing_date field.',
                                        category='ERROR', exception=e)             

                    self.clear_extra_tabs()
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
            self.parse_table()
            scrape_retries = 1
        else:
            scrape_complete = True

    def goto_next_page(self):
        try:
            next_page_button = WebDriverWait(self.driver, timeout=5).until(
                EC.presence_of_element_located((By.XPATH, "(//a[normalize-space()='Next'])[2]"))
            )
            self.driver.execute_script("arguments[0].click();", next_page_button)
            return True
        except:
            return False
        
    def extract_published_date(self,text):
        match = re.search(r"\d{1,2}/\d{1,2}/\d{4}", text)
        if match:
            extracted_date = match.group()
            return extracted_date
        else:
            return None
  
    def parse_date(self,row=None):
        global date_matched_retry, golbal_break
        try:
            published_date = WebDriverWait(row, timeout=5).until(
                    EC.presence_of_element_located((By.XPATH, "./div/div[2]/small"))
                ).text.strip()
            published_date = self.extract_published_date(published_date)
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
            
    def tander_details_page(self,row=None,url=None,retries=2):
        try:
            tander_details_link = WebDriverWait(row, timeout=5).until(
                            EC.presence_of_element_located((By.XPATH, "./h1/a"))
                        ).get_attribute("href")
            self.td.data['documents'] = tander_details_link
            # Open the link in a new tab using JavaScript when href link found
            self.driver.execute_script(f"window.open('{tander_details_link}', '_blank');")
            self.goto_tab(1)
            return True
        except Exception as e:
            if retries == 0:
                self.logger.log(
                    message=f"Ran out of retries. tander details page isn't loading. TERMINATING SCRIPT.",
                    category='CRITICAL', exception=e)
                self.clear_extra_tabs()
                return False
            else:
                self.logger.log(
                    message=f"Error occurred while parsing tander details page. try agin to load page. retries left: {retries}",
                    category='ERROR', exception=e)
                retries -= 1
                time.sleep(2)
                self.clear_extra_tabs()
                self.tander_details_page(self,row=row,retries=retries)
                
    def set_static_values(self):
        # Filling in static fields
        self.td.data['tender_type'] = "Live"
        self.td.data['tender_competition'] = "Not-Specified"
        self.td.data['country'] = "United States"
        self.td.data['emd'] = "Refer Documents"
        self.td.data['estimated_cost'] = "Refer Documents"
        self.td.data['big_ref_no'] = "Refer Documents"
        self.td.data['sectors'] = "Refer Documents"
        self.td.data['regions'] = "Northern America, America"
        self.td.data['funding_agency'] = "Self-Funded"

    def clean_data(self):
        # Cleaning data and additional formatting
        try:
            self.td.cleanup(filler='', translate_fields=[]) #'tender_title','description'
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
    
    def extract_phone_numbers(self,text):
        """
        Extracts phone numbers from the given text and returns them as a single string.

        :param text: The input string containing phone numbers.
        :return: A string of extracted phone numbers separated by spaces.
        """
        phone_pattern = re.compile(r"""
            (\+?\d{1,2}\s?)?            # Optional country code (+1, 1, etc.)
            (\(?\d{3}\)?[\s.-]?)        # Area code with optional parentheses
            (\d{3})[\s.-]?              # First 3 digits
            (\d{4})                     # Last 4 digits
        """, re.VERBOSE)

        matches = phone_pattern.findall(text)

        # Format extracted phone numbers as a single string
        phone_numbers = " ".join("".join(match).strip() for match in matches)

        return phone_numbers

    def extract_email(self,text):
        # Regex pattern to match an email
        email_pattern = r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"
        
        # Search for the email in the given text
        match = re.search(email_pattern, text)
        
        # Return the email if found, otherwise return None
        return match.group() if match else None

    def extract_contact_person(self,text):
        # Split the text by newlines and return the first line
        return text.split("\n")[0] 

    def extract_due_datetime(self,text):
        # Regex pattern to match date and time in the format MM/DD/YYYY HH:MM AM/PM
        pattern = r"\d{1,2}/\d{1,2}/\d{4} \d{1,2}:\d{2} [APM]{2}"
        
        # Search for the date-time pattern in the text
        match = re.search(pattern, text)
        
        # Return the extracted date-time if found, otherwise return None
        return match.group() if match else None

    def extract_tender_no(self,text):
        # Regex pattern to match PIN starting with #
        pattern = r"#\w+"
        
        # Search for the PIN in the text
        match = re.search(pattern, text)
        
        # Return the extracted PIN if found, otherwise return None
        return match.group() if match else None


class CA_Scraper:
    def __init__(self):
        self.total_scraped = 0
        self.pages_parsed = 0
        self.logger = logger

        # Ignoring all warnings from modules
        warnings.filterwarnings("ignore", category=FutureWarning)

        # Suppress all logs below ERROR level
        logging.basicConfig(level=logging.ERROR)

        self.logger.log(f"Starting data fetching between dates {self.date_after_n_days(START_DAYS_AGO,'%m/%d/%Y')} to {self.date_after_n_days(END_DAYS_AGO,'%m/%d/%Y')}.",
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
        # Setting state to 'published'
        try:
            procurement_click = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//a[normalize-space()='Procurement' and @class='procurement']"))
            ).click()
            self.logger.log(message="click on Procurement.",category="INFO")
            time.sleep(2)

            filter_click = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//button[normalize-space()='Filter']"))
            ).click()
            self.logger.log(message="click on Filter.",category="INFO")

            search_only = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "(//label[normalize-space()='Yes'])[2]"))
            ).click()
            self.logger.log(message="click on Click on Search only current ads (Yes).",category="INFO")
            
            click_on_notice_type = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//label[normalize-space()='Notice Type:']/following-sibling::div"))
            ).click()
            self.logger.log(message="click on Notice type.",category="INFO")

            click_on_award = WebDriverWait(self.driver, timeout=3).until(
                EC.presence_of_element_located((By.XPATH, "//option[normalize-space()='Award']"))
            ).click()
            self.logger.log(message="click on Award.",category="INFO")
            
            submit_button = WebDriverWait(self.driver, timeout=3).until(
                EC.presence_of_element_located((By.XPATH, "//button[normalize-space()='Submit']"))
            ).click()
            self.logger.log(message="click on submit button.",category="INFO")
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
            EC.presence_of_all_elements_located((By.XPATH, "//div[@class='notice-container']"))
        )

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

                '''change the below code to based on main page and the details page data available'''

                date_in_range = self.parse_date(row=table_rows[row_index])
                if date_in_range:

                    try:
                        self.ca.data['title'] = table_rows[row_index].find_element(By.XPATH,"./h1/a").text.strip()
                        self.logger.log(message='Successfully scraped title field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping title field.',
                                        category='ERROR', exception=e)

                    try:
                        self.ca.data['description'] = table_rows[row_index].find_element(By.XPATH,"./h1/a").text.strip()
                        self.logger.log(message='Successfully scraped description field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping description field.',
                                        category='ERROR', exception=e)    


                    details_page = self.tander_details_page(row=table_rows[row_index])
                    if details_page:     
                        
                        try:
                            authority_name_tag1= WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "//label[normalize-space()='Agency Name']/preceding-sibling::div"))).text.strip()
                            authority_name_tag2= WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "//label[normalize-space()='Agency Division']/preceding-sibling::div"))).text.strip()
                            self.ca.data['org_name'] = f"{authority_name_tag1} {authority_name_tag2}" 
                            self.logger.log(message='Successfully scraped org_name field.',
                                            category='DEBUG')
                        except Exception as e:
                            try:
                                authority_name_tag1= WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "//label[normalize-space()='Agency Name']/preceding-sibling::div"))).text.strip()
                                self.ca.data['org_name'] = f"{authority_name_tag1}"
                                self.logger.log(message='Successfully scraped org_name field.',
                                            category='DEBUG')
                            except Exception as e:
                                self.logger.log(message='Error scraping org_name field.',
                                            category='ERROR', exception=e)
                            
                        try:
                            telephone_tag = self.driver.find_element(By.XPATH, "//label[normalize-space()='Contact Information']/preceding-sibling::div").text.strip()
                            telephone = self.extract_phone_numbers(telephone_tag)
                            self.ca.data['telephone_no'] = telephone
                            self.logger.log(message='Successfully scraped telephone_no field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.ca.data['telephone_no'] = "Refer to Documents"
                            self.logger.log(message='The telephone_no field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')
                                       
                        try:
                            email = self.driver.find_element(By.XPATH, "//label[normalize-space()='Contact Information']/preceding-sibling::div").text.strip()
                            email = self.extract_email(email)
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
                            Contract_tag = self.driver.find_element(By.XPATH, "//label[normalize-space()='Contact Information']/preceding-sibling::div").text.strip()
                            contact_person = self.extract_contact_person(Contract_tag)
                            self.ca.data['contact_person'] = contact_person
                            self.logger.log(message='Successfully scraped contact_person field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.ca.data['contact_person'] = "Refer to Documents"
                            self.logger.log(message='The contact_person field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')                         
                            
                        try:
                            contractor_details_tag1 = self.driver.find_element(By.XPATH,"//label[normalize-space()='Vendor Information']/preceding-sibling::div").text.strip()
                            contractor_details_tag2 = self.driver.find_element(By.XPATH,"//label[normalize-space()='Contract Amount']/preceding-sibling::div").text.strip()
                            self.ca.data['contractor_details'] = f"{contractor_details_tag1} {contractor_details_tag2}"
                            self.logger.log(message='Successfully scraped contractor_details field.',
                                            category='DEBUG')
                        except Exception as e:
                            try:
                                contractor_details_tag1 = self.driver.find_element(By.XPATH,"//label[normalize-space()='Vendor Information']/preceding-sibling::div").text.strip()
                                self.ca.data['contractor_details'] = contractor_details_tag1
                                self.logger.log(message='Successfully scraped contractor_details field.',
                                            category='DEBUG')
                            except:
                                self.ca.data['contractor_details'] = "Refer to Documents"
                                self.logger.log(message='The concontractor_detailstact_person field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')                         
                            
                        try:
                            tender_no_tag =  self.driver.find_element(By.XPATH, "//label[normalize-space()='PIN']/preceding-sibling::div").text.strip()
                            tender_no = self.extract_tender_no(tender_no_tag)
                            self.ca.data['tender_notice_no'] = tender_no
                            self.logger.log(message='Successfully scraped tender_notice_no field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='Error scraping tender_notice_no field.',
                                            category='ERROR', exception=e)

                        try:
                            tender_no_tag =  self.driver.find_element(By.XPATH, "//label[normalize-space()='PIN']/preceding-sibling::div").text.strip()
                            tender_no = self.extract_tender_no(tender_no_tag)
                            self.ca.data['uid'] = tender_no
                            self.logger.log(message='Successfully scraped uid field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='Error scraping uid field.',
                                            category='ERROR', exception=e)    
                        
                    self.clear_extra_tabs()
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
                EC.presence_of_element_located((By.XPATH, "(//a[normalize-space()='Next'])[2]"))
            )
            self.driver.execute_script("arguments[0].click();", next_page_button)
            return True
        except:
            return False

    def extract_published_date(self,text):
        match = re.search(r"\d{1,2}/\d{1,2}/\d{4}", text)
        if match:
            extracted_date = match.group()
            return extracted_date
        else:
            return None

    def parse_date(self,row=None):
        global date_matched_retry, golbal_break
        try:
            published_date = WebDriverWait(row, timeout=5).until(
                    EC.presence_of_element_located((By.XPATH, "./div/div[2]/small"))
                ).text.strip()
            published_date = self.extract_published_date(published_date)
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
        except:
            self.logger.log(message='Could not scrape original_awards_publish_date field.',
                            category='WARNING')
            return False
            
    def tander_details_page(self,row=None,url=None,retries=2):
        try:
            tander_details_link = WebDriverWait(row, timeout=5).until(
                            EC.presence_of_element_located((By.XPATH, "./h1/a"))
                        ).get_attribute("href")
            self.ca.data['documents'] = tander_details_link
            # Open the link in a new tab using JavaScript when href link found
            self.driver.execute_script(f"window.open('{tander_details_link}', '_blank');")
            self.goto_tab(1)
            return True
        except Exception as e:
            if retries == 0:
                self.logger.log(
                    message=f"Ran out of retries. tander details page isn't loading. TERMINATING SCRIPT.",
                    category='CRITICAL', exception=e)
                self.clear_extra_tabs()
                return False
            else:
                self.logger.log(
                    message=f"Error occurred while parsing tander details page. try agin to load page. retries left: {retries}",
                    category='ERROR', exception=e)
                retries -= 1
                time.sleep(2)
                self.clear_extra_tabs()
                self.tander_details_page(self,row=row,retries=retries)
                
    def set_static_values(self):
        # Filling in static fields
        self.ca.data['org_address'] = "United States"
        self.ca.data['project_location'] = "United States"
        self.ca.data['big_ref_no'] = "Refer Documents"
        self.ca.data['cpv_codes'] = "Refer Documents"
        self.ca.data['regions'] = "Northern America, America"
        self.ca.data['funding_agency'] = "Self-Funded"
        
    def clean_data(self):
        # Cleaning data and additional formatting
        try:
            self.ca.cleanup(filler='', translate_fields=[]) #'title','description'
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

    def extract_phone_numbers(self,text):
        """
        Extracts phone numbers from the given text and returns them as a single string.

        :param text: The input string containing phone numbers.
        :return: A string of extracted phone numbers separated by spaces.
        """
        phone_pattern = re.compile(r"""
            (\+?\d{1,2}\s?)?            # Optional country code (+1, 1, etc.)
            (\(?\d{3}\)?[\s.-]?)        # Area code with optional parentheses
            (\d{3})[\s.-]?              # First 3 digits
            (\d{4})                     # Last 4 digits
        """, re.VERBOSE)

        matches = phone_pattern.findall(text)

        # Format extracted phone numbers as a single string
        phone_numbers = " ".join("".join(match).strip() for match in matches)

        return phone_numbers

    def extract_email(self,text):
        # Regex pattern to match an email
        email_pattern = r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"
        
        # Search for the email in the given text
        match = re.search(email_pattern, text)
        
        # Return the email if found, otherwise return None
        return match.group() if match else None

    def extract_contact_person(self,text):
        # Split the text by newlines and return the first line
        return text.split("\n")[0] 

    def extract_due_datetime(self,text):
        # Regex pattern to match date and time in the format MM/DD/YYYY HH:MM AM/PM
        pattern = r"\d{1,2}/\d{1,2}/\d{4} \d{1,2}:\d{2} [APM]{2}"
        
        # Search for the date-time pattern in the text
        match = re.search(pattern, text)
        
        # Return the extracted date-time if found, otherwise return None
        return match.group() if match else None

    def extract_tender_no(self,text):
        # Regex pattern to match PIN starting with #
        pattern = r"#\w+"
        
        # Search for the PIN in the text
        match = re.search(pattern, text)
        
        # Return the extracted PIN if found, otherwise return None
        return match.group() if match else None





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