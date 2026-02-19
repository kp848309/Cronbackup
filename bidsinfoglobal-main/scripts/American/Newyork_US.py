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


URL = "https://www.nyscr.ny.gov/adsOpen.cfm"
WEB_URL_NAME = "Newyork_US"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = "%m/%d/%Y"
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

        self.logger.log(f"Starting data fetching between dates {self.date_after_n_days(START_DAYS_AGO,"%d/%m/%Y")} to {self.date_after_n_days(END_DAYS_AGO,"%d/%m/%Y")}.",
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
                self.login()
                self.logger.log(message=f"Webpage loaded successfully.",
                                category='INFO')
            except Exception as e:
                scrape_retries -= 1
                self.logger.log(message="Page could not be loaded. TERMINATING SCRIPT.",
                                category='CRITICAL', exception=e)

            self.select_page_count()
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
    
    def login(self, login_url = "https://www.nyscr.ny.gov/login.cfm"):
        fn.load_page(self.driver, url=login_url)
        self.logger.log(message=f"Webpage loaded login page successfully.",
                                category='INFO')
        try:
            
            username = WebDriverWait(self.driver, timeout=8).until(
                    EC.presence_of_element_located((By.XPATH, '//input[@id="username"]'))
                ).send_keys('kp848309')
            
            password = WebDriverWait(self.driver, timeout=8).until(
                    EC.presence_of_element_located((By.XPATH, '//input[@id="password"]'))
                ).send_keys('Tenders@123456')
            
            login_button = self.driver.find_element(By.XPATH, '//input[@name="Submit"]').click()
            time.sleep(2)
            self.driver.get(url=URL)
        except Exception as e:
            self.logger.log(message="Error in login page",
                            category='ERROR', exception=e)
        
    def select_page_count(self):
        '''impliment this on serch setup'''
        try:
            page_option = WebDriverWait(self.driver, timeout=8).until(
                EC.presence_of_element_located((By.XPATH, '//select[@id="numPer"]'))
            )
           # Create Select object from the dropdown element
            select = Select(page_option)
            
            # Select the option with value '50'
            select.select_by_value("50")
            time.sleep(5)
        except Exception as e:
            self.logger.log(message="Error updateing page par data limit",
                            category='ERROR', exception=e)
            
    def parse_table(self):
        global scrape_retries, scrape_complete,golbal_break
        MAX_RETRIES = 2
        row_index = 0
        retries = MAX_RETRIES
        time.sleep(3)
        table_rows = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_all_elements_located((By.XPATH, '//table[@class="resultsTable"]/tbody/tr'))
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
                # time.sleep(1) # reduce scraping rate
                # Collecting fields that are available in table and #move to details page

                # incase data in first page table use table_rows[row_index] instend of self.driver
                date_in_range = self.parse_date(row=table_rows[row_index])
                if date_in_range:
                    try:
                        self.td.data['authority_name'] = table_rows[row_index].find_element(By.XPATH, ".//div[contains(.,'Agency:') and @class='labelText']/following-sibling::div[1]").text.strip()
                        self.logger.log(message='Successfully scraped authority_name field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.td.data['authority_name'] = 'Refer Documents'
                        self.logger.log(message='No Found authority_name field, Set it to Refer Documents.',
                                    category='WARNING') 
                           
                        
                    try:
                        self.td.data['tender_title'] = self.td.data['description'] = table_rows[row_index].find_element(By.XPATH, ".//div[contains(.,'Title:') and @class='labelText']/following-sibling::div[1]").text.strip()
                        self.logger.log(message='Successfully scraped tender_title field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping tender_title and description fields.',
                                        category='ERROR', exception=e)                                      
                        
                    try:
                        closing_date = table_rows[row_index].find_element(By.XPATH, ".//div[contains(.,'Due Date:') and @class='labelText']/following-sibling::div[1]").text.strip()
                        self.td.data['closing_date'] = fn.format_date(closing_date, EXISTING_DATE_FORMAT)
                        self.logger.log(message='Successfully scraped closing_date field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.td.data['closing_date'] = fn.date_after_n_months(6,fn.get_dwt()) #Use only if mentioned in the document
                        self.logger.log(message='No Found closing_date field, Set it to 6 month latter date.',
                                    category='WARNING')  

                    # incase data in first page table use table_rows[row_index] instend of self.driver
                    self.td.data['documents'] = url =WebDriverWait(table_rows[row_index], timeout=10).until(EC.presence_of_element_located((By.XPATH, "./td[3]//a"))).get_attribute('href')
                            
                    details_page = self.tander_details_page(url=url)      

                    try:
                        contect_info = WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "//a[@id='ui-id-2']"))).click()
                        info_details = WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "//div[@class='addContentReview'][1]"))).text.strip()
                        self.td.data['address'] = info_details.split('Ph:')[0].strip().replace('\n','')
                        email = self.extract_email(info_details)
                        if email:
                            self.td.data['email'] = email
                        else:
                            self.td.data['email'] = "Refer Documents"
                        contact_no = self.find_contact_no(info_details)
                        if email:
                            self.td.data['telephone'] = contact_no
                        else:
                            self.td.data['telephone'] = "Refer Documents"

                        contact_person = self.extract_person_name(info_details)
                        if email:
                            self.td.data['contact_person'] = contact_person
                        else:
                            self.td.data['contact_person'] = "Refer Documents"
                        self.logger.log(message='Successfully scraped address,email,telephone,contact_person field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.td.data['address'] = 'New York, United States'
                        self.td.data['telephone'] = "Refer Documents"
                        self.td.data['email'] = "Refer Documents"
                        self.td.data['contact_person'] = "Refer Documents"
                        self.logger.log(message='No Found address,email,telephone,contact_person field, Set it to New York, United States.',category='WARNING')
                    
                    try:
                        self.td.data['tender_no'] = self.driver.find_element(By.XPATH, '//ul[normalize-space()="Contract Number:"]/following-sibling::p[1]').text.strip()
                        self.logger.log(message='Successfully scraped tender_no field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='No Found tender_no field, Set it to Refer Documents.',
                                        category='WARNING')      
                    # Cleaning and Storing Data
                    self.clean_data()
                    self.json_saver.update(self.td.data)
                    self.logger.log(message=f'Document data added to csv.',
                                    category='INFO')

                    self.total_scraped += 1
                    self.logger.log(
                        message=f"Documents scraped in this session: {self.total_scraped}. Current Page: {self.pages_parsed + 1}",
                        category='INFO')
                    self.clear_extra_tabs()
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
                EC.presence_of_element_located((By.XPATH, "(//a[contains(text(),'Next »')])[1]"))
            )
            self.driver.execute_script("arguments[0].click();", next_page_button)
            return True
        except:
            return False
        
    def parse_date(self,row=None):
        global date_matched_retry, golbal_break
        try:
            published_date = WebDriverWait(row, timeout=5).until(
                    EC.presence_of_element_located((By.XPATH, ".//div[contains(.,'Issue Date:') and @class='labelText']/following-sibling::div[1]"))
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
            
    def tander_details_page(self,row=None,url=None,retries=2):
        try:
            # Open the link in a new tab using JavaScript when href link found
            self.driver.execute_script(f"window.open('{url}', '_blank');")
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
        self.td.data['emd'] = "Refer Documents"
        self.td.data['estimated_cost'] = "Refer Documents"
        self.td.data['fax_number'] = "Refer Documents"
        self.td.data['tender_competition'] = "Not-Specified"
        self.td.data['country'] = "United States"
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
    
    def extract_email(self,text):
        email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
        match = re.search(email_pattern, text)
        if match:
            return match.group(0)
        return ""

    def find_contact_no(self,text):
        # Regular expression to find a phone number in the format 123-456-7890
        phone_pattern = r"\b\d{3}-\d{3}-\d{4}\b"
        match = re.search(phone_pattern, text)
        return match.group() if match else None

    def extract_person_name(self,text):
        # Split the text into lines
        lines = text.splitlines()
        
        # Keywords to identify job titles
        job_title_keywords = [
            'Clerk', 'Officer', 'Manager', 'Coordinator', 'Director', 
            'Engineer', 'Specialist', 'Buyer', 'Administrator'
        ]
        
        # Traverse lines to find the name
        for i, line in enumerate(lines):
            # Check if the line contains a job title keyword
            if any(keyword in line for keyword in job_title_keywords):
                if i > 0:  # Ensure there's a line above
                    return lines[i - 1].strip()  # Return the preceding line as the name
        
        # If no job title is detected, return None
        return None


class CA_Scraper:
    #done
    def __init__(self):
        self.total_scraped = 0
        self.pages_parsed = 0
        self.logger = logger

        # Ignoring all warnings from modules
        warnings.filterwarnings("ignore", category=FutureWarning)

        # Suppress all logs below ERROR level
        logging.basicConfig(level=logging.ERROR)

        self.logger.log(f"Starting data fetching between dates {self.date_after_n_days(START_DAYS_AGO,"%d/%m/%Y")} to {self.date_after_n_days(END_DAYS_AGO,"%d/%m/%Y")}.",
                        category='INFO')
        self.json_saver = output_json.DataSaver(SCRIPT_NAME, fields=config.CA_FIELDS)

        self.main()

        # Save any unsaved data to json
        self.json_saver.save_to_json()
        self.logger.log(f"All data stored as JSON. SCRAPED {self.total_scraped} documents.",
                        category='INFO')

    #done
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
                self.login()
                self.logger.log(message=f"Webpage loaded successfully.",
                                category='INFO')
            except Exception as e:
                scrape_retries -= 1
                self.logger.log(message="Page could not be loaded. TERMINATING SCRIPT.",
                                category='CRITICAL', exception=e)

            self.select_page_count()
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
    
    #done
    def login(self, login_url = "https://www.nyscr.ny.gov/login.cfm"):
        fn.load_page(self.driver, url=login_url)
        self.logger.log(message=f"Webpage loaded login page successfully.",
                                category='INFO')
        try:
            username = WebDriverWait(self.driver, timeout=8).until(
                    EC.presence_of_element_located((By.XPATH, '//input[@id="username"]'))
                ).send_keys('kp848309')
            
            password = WebDriverWait(self.driver, timeout=8).until(
                    EC.presence_of_element_located((By.XPATH, '//input[@id="password"]'))
                ).send_keys('Tenders@123456')
            
            login_button = self.driver.find_element(By.XPATH, '//input[@name="Submit"]').click()
            time.sleep(2)
            self.driver.get(url=URL)
        except Exception as e:
            self.logger.log(message="Error in login page",
                            category='ERROR', exception=e)

    #done    
    def select_page_count(self):
        '''impliment this on serch setup'''
        try:
            page_option = WebDriverWait(self.driver, timeout=8).until(
                EC.presence_of_element_located((By.XPATH, '//select[@id="numPer"]'))
            )
           # Create Select object from the dropdown element
            select = Select(page_option)
            
            # Select the option with value '50'
            select.select_by_value("50")
            time.sleep(5)
        except Exception as e:
            self.logger.log(message="Error updateing page par data limit",
                            category='ERROR', exception=e)

    #done           
    def parse_table(self):
        global scrape_retries, scrape_complete,golbal_break
        MAX_RETRIES = 2
        row_index = 0
        retries = MAX_RETRIES
        time.sleep(7)
        table_rows = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_all_elements_located((By.XPATH, '//table[@class="resultsTable"]/tbody/tr'))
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
                # time.sleep(1) # reduce scraping rate
                # Collecting fields that are available in table and #move to details page

                # incase data in first page table use table_rows[row_index] instend of self.driver
                

                try:
                    # self.ca.data['org_name'] = table_rows[row_index].find_element(By.XPATH, ".//div[contains(.,'Agency:') and @class='labelText']/following-sibling::div[1]").text.strip()
                    self.ca.data['org_name'] = WebDriverWait(table_rows[row_index], timeout=10).until(EC.presence_of_element_located((By.XPATH, ".//div[contains(.,'Agency:') and @class='labelText']/following-sibling::div[1]"))).text.strip()
                    self.logger.log(message='Successfully scraped org_name field.',
                                    category='DEBUG')
                except Exception as e:
                    self.ca.data['org_name'] = 'Refer Documents'
                    self.logger.log(message='No Found org_name field, Set it to Refer Documents.',
                                category='WARNING') 
                        
                    
                try:
                    self.ca.data['title'] = self.ca.data['description'] = table_rows[row_index].find_element(By.XPATH, ".//div[contains(.,'Title:') and @class='labelText']/following-sibling::div[1]").text.strip()
                    self.logger.log(message='Successfully scraped title field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping title and description fields.',
                                    category='ERROR', exception=e)                                      
                    

                # incase data in first page table use table_rows[row_index] instend of self.driver
                self.ca.data['documents'] = url =WebDriverWait(table_rows[row_index], timeout=10).until(EC.presence_of_element_located((By.XPATH, "./td[3]//a"))).get_attribute('href')
                        
                details_page = self.tander_details_page(url=url)      
                date_in_range = self.parse_date()

                if date_in_range:
                    try:
                        self.ca.data['contractor_details'] = self.driver.find_element(By.XPATH, "//div[normalize-space()='Awards:']/following-sibling::div[1]").text.strip()
                        self.logger.log(message='Successfully scraped contractor_details field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='No Found contractor_details field, Set it to Refer Documents.',
                                        category='WARNING')    
                
                    try:
                        contect_info = WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "//a[@id='ui-id-2']"))).click()
                        info_details = WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "//div[@class='addContentReview'][1]"))).text.strip()
                        self.ca.data['org_address'] = info_details.split('Ph:')[0].strip().replace('\n','')
                        email = self.extract_email(info_details)
                        if email:
                            self.ca.data['email'] = email
                        else:
                            self.ca.data['email'] = "Refer Documents"
                        contact_no = self.find_contact_no(info_details)
                        if email:
                            self.ca.data['telephone_no'] = contact_no
                        else:
                            self.ca.data['telephone_no'] = "Refer Documents"

                        contact_person = self.extract_person_name(info_details)
                        if email:
                            self.ca.data['contact_person'] = contact_person
                        else:
                            self.ca.data['contact_person'] = "Refer Documents"
                        self.logger.log(message='Successfully scraped address,email,telephone,contact_person field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.ca.data['org_address'] = 'New York, United States'
                        self.ca.data['telephone_no'] = "Refer Documents"
                        self.ca.data['email'] = "Refer Documents"
                        self.ca.data['contact_person'] = "Refer Documents"
                        self.logger.log(message='No Found address,email,telephone,contact_person field, Set it to New York, United States.',category='WARNING')
                    
                    try:
                        self.ca.data['tender_notice_no'] = self.ca.data['uid'] = self.driver.find_element(By.XPATH, '//ul[normalize-space()="Contract Number:"]/following-sibling::p[1]').text.strip()
                        self.logger.log(message='Successfully scraped tender_notice_no field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='No Found tender_notice_no field, Set it to Refer Documents.',
                                        category='WARNING')      
                        
                    try:
                        self.ca.data['project_location'] = self.driver.find_element(By.XPATH, '//ul[normalize-space()="Location:"]/following-sibling::p[1]').text.strip()
                        self.logger.log(message='Successfully scraped project_location field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='No Found project_location field, Set it to Refer Documents.',
                                        category='WARNING')      
                    # Cleaning and Storing Data
                    self.clean_data()
                    self.json_saver.update(self.ca.data)
                self.logger.log(message=f'Document data added to csv.',
                                category='INFO')

                self.total_scraped += 1
                self.logger.log(
                    message=f"Documents scraped in this session: {self.total_scraped}. Current Page: {self.pages_parsed + 1}",
                    category='INFO')
                self.clear_extra_tabs()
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

    #done
    def goto_next_page(self):
        try:
            next_page_button = WebDriverWait(self.driver, timeout=5).until(
                EC.presence_of_element_located((By.XPATH, "(//a[contains(text(),'Next »')])[1]"))
            )
            self.driver.execute_script("arguments[0].click();", next_page_button)
            return True
        except:
            return False

    #done    
    def parse_date(self,row=None):
        global date_matched_retry, golbal_break
        try:
            published_date = WebDriverWait(self.driver, timeout=10).until(
                    EC.presence_of_element_located((By.XPATH, "//div[normalize-space()='Intent to award date:']/following-sibling::div[1]"))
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

            self.ca.data['original_awards_publish_date'] = published_date
            self.logger.log(message='Successfully scraped original_awards_publish_date field.',
                            category='DEBUG')
            return True
        except:
            self.logger.log(message='Could not scrape original_awards_publish_date field.',
                            category='WARNING')
            return False

    #done        
    def tander_details_page(self,row=None,url=None,retries=2):
        try:
            # Open the link in a new tab using JavaScript when href link found
            self.driver.execute_script(f"window.open('{url}', '_blank');")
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
    
    #done
    def set_static_values(self):
        # Filling in static fields
        self.ca.data['regions'] = "Northern America, America"
        self.ca.data['fax_number'] = "Refer Documents"
        self.ca.data['funding_agency'] = "Self-Funded"

    #done
    def clean_data(self):
        # Cleaning data and additional formatting
        try:
            self.ca.cleanup(filler='', translate_fields=[]) #'tender_title','description'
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
    
    def extract_email(self,text):
        email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
        match = re.search(email_pattern, text)
        if match:
            return match.group(0)
        return ""

    def find_contact_no(self,text):
        # Regular expression to find a phone number in the format 123-456-7890
        phone_pattern = r"\b\d{3}-\d{3}-\d{4}\b"
        match = re.search(phone_pattern, text)
        return match.group() if match else None

    def extract_person_name(self,text):
        # Split the text into lines
        lines = text.splitlines()
        
        # Keywords to identify job titles
        job_title_keywords = [
            'Clerk', 'Officer', 'Manager', 'Coordinator', 'Director', 
            'Engineer', 'Specialist', 'Buyer', 'Administrator'
        ]
        
        # Traverse lines to find the name
        for i, line in enumerate(lines):
            # Check if the line contains a job title keyword
            if any(keyword in line for keyword in job_title_keywords):
                if i > 0:  # Ensure there's a line above
                    return lines[i - 1].strip()  # Return the preceding line as the name
        
        # If no job title is detected, return None
        return None


if __name__ == '__main__':
    try:
        Scraper()
        SCRIPT_NAME = "CA_" + WEB_URL_NAME
        golbal_break = False
        date_matched_retry = 100000
        URL = 'https://www.nyscr.ny.gov/business/adsBidResults.cfm'
        CA_Scraper()
    except Exception as e:
        logger.log(message="Error while running script.",
                   category='ERROR', exception=e)