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


URL = "https://www.dtvp.de/Center/common/project/search.do?method=showExtendedSearch&fromExternal=true#eyJjcHZDb2RlcyI6W10sImNvbnRyYWN0aW5nUnVsZXMiOlsiVk9MIiwiVk9CIiwiVlNWR1YiLCJTRUtUVk8iLCJPVEhFUiJdLCJwdWJsaWNhdGlvblR5cGVzIjpbIkV4QW50ZSIsIlRlbmRlciJdLCJkaXN0YW5jZSI6MCwicG9zdGFsQ29kZSI6IiIsIm9yZGVyIjoiMCIsInBhZ2UiOiIxIiwic2VhcmNoVGV4dCI6IiIsInNvcnRGaWVsZCI6IlBST0pFQ1RfUFVCTElDQVRJT05fREFURV9MTkcifQ"
WEB_URL_NAME = "Dtvp_De"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = "%d.%m.%Y"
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

        self.logger.log(f"Starting data fetching between dates {self.date_after_n_days(START_DAYS_AGO,'%d/%m/%Y')} to {self.date_after_n_days(END_DAYS_AGO,'%d/%m/%Y')}.",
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
    
    #done
    def search_setup(self):
        # Setting state to 'published'
        try:
            try:
                allow_site = WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "//button[normalize-space()='Alles akzeptieren']"))).click()
                self.logger.log(message=f"Successfully click on Allow Permission Button.",
                                category='INFO')
            except:
                self.logger.log(message=f"allow permission button not found.",
                                category='DEBUG')
                
            self.login()
            # self.driver.execute_script("document.getElementById('ENGLISH').click();")
            self.logger.log(message=f"Select English language successfully.",
                                category='INFO')
            # Pause to observe the result (optional)
            time.sleep(4)

            self.logger.log(message=f"search setup done successfully.",
                                category='INFO')


        except Exception as e:
            self.logger.log(message="Advance search faild",
                            category='ERROR', exception=e)
        #page_count_setup

    #done
    def login(self):
        try:
            fn.load_page(self.driver, url='https://www.dtvp.de/Center/company/login.do?service=https%3A%2F%2Fwww.dtvp.de%2FCenter%2Fsecured%2Fcompany%2Fwelcome.do')
            uname = WebDriverWait(self.driver, timeout=15).until(EC.presence_of_element_located((By.XPATH, "//input[@id='login']"))).send_keys('bidsinfoglobal@gmail.com')
            password = WebDriverWait(self.driver, timeout=15).until(EC.presence_of_element_located((By.XPATH, "//input[@id='password']"))).send_keys('Tenders@123')
            click_login = WebDriverWait(self.driver, timeout=15).until(EC.presence_of_element_located((By.XPATH, "//input[@title='Angaben senden']"))).click()
            self.logger.log(message=f"search setup done successfully.",
                                category='INFO')
            fn.load_page(self.driver, url=URL)
        except Exception as e:
            self.logger.log(message="Login failed",
                            category='ERROR', exception=e)
    
    #done
    def parse_table(self):
        global scrape_retries, scrape_complete,golbal_break
        MAX_RETRIES = 2
        row_index = 0
        retries = MAX_RETRIES
        time.sleep(3)
        table_rows = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_all_elements_located((By.XPATH, "//tbody/tr"))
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
                date_in_range = self.parse_date(row=table_rows[row_index])


                # incase data in first page table use table_rows[row_index] instend of self.driver
                # self.td.data['documents'] = url =WebDriverWait(table_rows[row_index], timeout=10).until(EC.presence_of_element_located((By.XPATH, "./td[1]/a"))).get_attribute('href')

                '''change the below code to based on main page and the details page data available'''

                
                if date_in_range:
                    try:
                        self.td.data['authority_name'] = WebDriverWait(table_rows[row_index], timeout=10).until(EC.presence_of_element_located((By.XPATH, "./td[5]"))).text.strip()
                        self.logger.log(message='Successfully scraped authority_name field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping authority_name field.',
                                        category='ERROR', exception=e)
                    
                    try:
                        self.td.data['tender_title'] = self.td.data['description'] = table_rows[row_index].find_element(By.XPATH, "./td[3]").text.strip()
                        self.logger.log(message='Successfully scraped tender_title, description field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping tender_title, description field.',
                                        category='ERROR', exception=e)                    
                        
                    try:
                        closing_date = table_rows[row_index].find_element(By.XPATH, "./td[2]").text.strip()
                        self.td.data['closing_date'] = fn.format_date(closing_date, EXISTING_DATE_FORMAT)
                        self.logger.log(message='Successfully scraped closing_date field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.td.data['closing_date'] = fn.date_after_n_months(6,fn.get_dwt()) #Use only if mentioned in the document
                        self.logger.log(message='No  closing_date found set it to after 6 months date field.',
                                    category='WARNING')             
                           
                    details_page = self.tander_details_page(row=table_rows[row_index])

                    

                    try:
                        self.td.data['tender_no'] =  WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "//div[contains(.,'Ausschreibungs-ID')]/following-sibling::div[@class='control-group']"))).text.strip()
                        self.logger.log(message='Successfully scraped tender_no field.',
                                    category='DEBUG')
                    except:
                        try:
                            self.td.data['tender_no'] =  WebDriverWait(self.driver, timeout=15).until(EC.presence_of_element_located((By.XPATH, "//label[normalize-space()='Bekanntmachungs-ID:']/following-sibling::div"))).text.strip()
                            self.logger.log(message='Successfully scraped tender_no field.',
                                        category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='Error scraping tender_no field.',
                                            category='ERROR', exception=e)      
                            
                    self.td.data['documents'] = self.driver.current_url
                    product_details_page_found = False
                    try:
                        product_details_page = self.driver.find_element(By.XPATH, '//a[normalize-space()="Verfahrensangaben"]').click() 
                        product_details_page_found = True
                        self.logger.log(message='Successfully click on product_details_page.',
                                        category='DEBUG')
                    
                    except:
                        self.td.data['address'] = "Refer Documents"
                        self.td.data['telephone'] = "Refer Documents"
                        self.td.data['fax_number'] = "Refer Documents"
                        self.td.data['email'] = "Refer Documents"
                        self.td.data['contact_person'] = "Refer Documents"
                        self.logger.log(message='No product_details_page found.',
                                        category='INFO')  
 
                    if product_details_page_found:
                        try:
                            address = WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "(//label[contains(normalize-space(),'Postanschrift')]/following-sibling::div/span)[1]"))).text.strip()
                            postol_code = self.driver.find_element(By.XPATH, "(//label[contains(normalize-space(),'Postleitzahl')]/following-sibling::div/span)[1]").text.strip()
                            location = self.driver.find_element(By.XPATH, "(//label[contains(normalize-space(),'Ort')]/following-sibling::div/span)[1]").text.strip()
                            country = self.driver.find_element(By.XPATH, "(//label[contains(normalize-space(),'Land')]/following-sibling::div/span)[1]").text.strip()
                            self.td.data['address'] = f"{address}, {postol_code}, {location}, {country}"  # if add anything add here + str
                            self.logger.log(message='Successfully scraped address field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='Error scraping address field.',
                                            category='ERROR', exception=e)
                            
                        try:
                            self.td.data['telephone'] = self.driver.find_element(By.XPATH, "(//label[contains(normalize-space(),'Telefon')]/following-sibling::div/span)[1]").text.strip()
                            self.logger.log(message='Successfully scraped telephone field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='Error scraping telephone field.',
                                            category='ERROR', exception=e)   
                            
                        try:
                            self.td.data['fax_number'] = self.driver.find_element(By.XPATH, "(//label[contains(normalize-space(),'Fax')]/following-sibling::div/span)[1]").text.strip()
                            self.logger.log(message='Successfully scraped fax_number field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='Error scraping fax_number field.',
                                            category='ERROR', exception=e)   
                                            
                        try:
                            email = self.driver.find_element(By.XPATH, "(//label[contains(normalize-space(),'E-Mail')]/following-sibling::div/span)[1]").text.strip()
                            if email and fn.is_valid_email(email):
                                self.td.data['email'] = email
                            else:
                                self.td.data['email'] = 'Refer Documents'
                            self.logger.log(message='Successfully scraped email field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='Error scraping email field.',
                                            category='ERROR', exception=e)

                        try:
                            self.td.data['contact_person'] = self.driver.find_element(By.XPATH, "(//label[contains(normalize-space(),'Kontaktstelle')]/following-sibling::div/span)[1]").text.strip()
                            self.logger.log(message='Successfully scraped contact_person field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='Error scraping contact_person field.',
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
                self.clear_extra_tabs()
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
        global START_PAGE
        try:
            next_page_button = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//a[@id='nextPage' and @class='browseForward waitClick']"))
            )
            self.driver.execute_script("arguments[0].click();", next_page_button)
            START_PAGE +=1
            self.logger.log(message=f'Successfully move to page. {START_PAGE}',
                                        category='DEBUG')
            return True
        except Exception as e:
            self.logger.log(message=f'Error move to page. {START_PAGE}',
                                        category='CRITICAL', exception=e)
            return False

    #done 
    def parse_date(self,row=None):
        global date_matched_retry, golbal_break
        try:
            published_date = WebDriverWait(row, timeout=15).until(
                    EC.presence_of_element_located((By.XPATH, "./td[1]"))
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
            
    #done        
    def tander_details_page(self,row=None,url=None,retries=2):
        try:
            tander_details_link = WebDriverWait(row, timeout=5).until(
                            EC.presence_of_element_located((By.XPATH, "./td[6]/a"))
                        ).click()
            
            # Open the link in a new tab using JavaScript when href link found
            # self.driver.execute_script(f"window.open('{url}', '_blank');")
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
        self.td.data['tender_type'] = "Live"
        self.td.data['tender_competition'] = "Not-Specified"
        self.td.data['country'] = "Germany"
        self.td.data['emd'] = "Refer Documents"
        self.td.data['estimated_cost'] = "Refer Documents"
        self.td.data['regions'] = "Western Europe, Europe"
        self.td.data['funding_agency'] = "Self-Funded"

    #done
    def clean_data(self):
        # Cleaning data and additional formatting
        try:
            self.td.cleanup(filler='', translate_fields=['address','contact_person','tender_title','description']) #'tender_title','description'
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
    

class CA_Scraper:
    def __init__(self):
        self.total_scraped = 0
        self.pages_parsed = 0
        self.logger = logger

        # Ignoring all warnings from modules
        warnings.filterwarnings("ignore", category=FutureWarning)

        # Suppress all logs below ERROR level
        logging.basicConfig(level=logging.ERROR)

        self.logger.log(f"Starting data fetching between dates {self.date_after_n_days(START_DAYS_AGO,'%d/%m/%Y')} to {self.date_after_n_days(END_DAYS_AGO,'%d/%m/%Y')}.",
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
    
    #done
    def search_setup(self):
        # Setting state to 'published'
        try:
            try:
                allow_site = WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "//button[normalize-space()='Alles akzeptieren']"))).click()
                self.logger.log(message=f"Successfully click on Allow Permission Button.",
                                category='INFO')
            except:
                self.logger.log(message=f"allow permission button not found.",
                                category='DEBUG')
            self.login()
            # self.driver.execute_script("document.getElementById('ENGLISH').click();")
            self.logger.log(message=f"Select English language successfully.",
                                category='INFO')
            # Pause to observe the result (optional)
            time.sleep(4)

            self.logger.log(message=f"search setup done successfully.",
                                category='INFO')


        except Exception as e:
            self.logger.log(message="Advance search faild",
                            category='ERROR', exception=e)
        #page_count_setup

    
    #done
    def login(self):
        try:
            fn.load_page(self.driver, url='https://www.dtvp.de/Center/company/login.do?service=https%3A%2F%2Fwww.dtvp.de%2FCenter%2Fsecured%2Fcompany%2Fwelcome.do')
            uname = WebDriverWait(self.driver, timeout=15).until(EC.presence_of_element_located((By.XPATH, "//input[@id='login']"))).send_keys('bidsinfoglobal@gmail.com')
            password = WebDriverWait(self.driver, timeout=15).until(EC.presence_of_element_located((By.XPATH, "//input[@id='password']"))).send_keys('Tenders@123')
            click_login = WebDriverWait(self.driver, timeout=15).until(EC.presence_of_element_located((By.XPATH, "//input[@title='Angaben senden']"))).click()
            self.logger.log(message=f"search setup done successfully.",
                                category='INFO')
            fn.load_page(self.driver, url=URL)
        except Exception as e:
            self.logger.log(message="Login failed",
                            category='ERROR', exception=e)
    
    #done
    def parse_table(self):
        global scrape_retries, scrape_complete,golbal_break
        MAX_RETRIES = 2
        row_index = 0
        retries = MAX_RETRIES
        time.sleep(3)
        table_rows = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_all_elements_located((By.XPATH, "//tbody/tr"))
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
                date_in_range = False
                date_in_range = self.parse_date(row=table_rows[row_index])


                '''change the below code to based on main page and the details page data available'''
                if date_in_range:
                    try:
                        self.ca.data['org_name'] = WebDriverWait(table_rows[row_index], timeout=10).until(EC.presence_of_element_located((By.XPATH, "./td[5]"))).text.strip()
                        self.logger.log(message='Successfully scraped org_name field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping org_name field.',
                                        category='ERROR', exception=e)
                    
                    try:
                        self.ca.data['title'] = table_rows[row_index].find_element(By.XPATH, "./td[3]").text.strip()
                        self.logger.log(message='Successfully scraped title field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping title field.',
                                        category='ERROR', exception=e)         
                      
                    details_page = self.tander_details_page(row=table_rows[row_index])

                    try:
                        self.ca.data['tender_notice_no'] =  self.ca.data['uid'] = WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "//div[contains(.,'Ausschreibungs-ID')]/following-sibling::div[@class='control-group']"))).text.strip()
                        self.logger.log(message='Successfully scraped tender_notice_no field.',
                                    category='DEBUG')
                    except:
                        try:
                            self.ca.data['tender_notice_no'] =  self.ca.data['uid'] = WebDriverWait(self.driver, timeout=15).until(EC.presence_of_element_located((By.XPATH, "//label[normalize-space()='Bekanntmachungs-ID:']/following-sibling::div"))).text.strip()
                            self.logger.log(message='Successfully scraped tender_notice_no field.',
                                        category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='Error scraping tender_notice_no field.',
                                            category='ERROR', exception=e)      
                            
                    self.ca.data['documents'] = self.driver.current_url
                    product_details_page_found = False
                    try:
                        product_details_page = self.driver.find_element(By.XPATH, '//a[normalize-space()="Verfahrensangaben"]').click() 
                        product_details_page_found = True
                        self.logger.log(message='Successfully click on product_details_page.',
                                        category='DEBUG')
                    
                    except:
                        self.ca.data['org_address'] = "Refer Documents"
                        self.ca.data['telephone_no'] = "Refer Documents"
                        self.ca.data['fax_number'] = "Refer Documents"
                        self.ca.data['email'] = "Refer Documents"
                        self.ca.data['contact_person'] = "Refer Documents"
                        self.logger.log(message='No product_details_page found.',
                                        category='INFO')  

                    if product_details_page_found:
                        try:
                            address = WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "(//label[contains(normalize-space(),'Postanschrift')]/following-sibling::div/span)[1]"))).text.strip()
                            postol_code = self.driver.find_element(By.XPATH, "(//label[contains(normalize-space(),'Postleitzahl')]/following-sibling::div/span)[1]").text.strip()
                            location = self.driver.find_element(By.XPATH, "(//label[contains(normalize-space(),'Ort')]/following-sibling::div/span)[1]").text.strip()
                            country = self.driver.find_element(By.XPATH, "(//label[contains(normalize-space(),'Land')]/following-sibling::div/span)[1]").text.strip()
                            self.ca.data['org_address'] = f"{address}, {postol_code}, {location}, {country}"  # if add anything add here + str
                            self.logger.log(message='Successfully scraped org_address field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='Error scraping org_address field.',
                                            category='ERROR', exception=e)
                            
                        try:
                            self.ca.data['telephone_no'] = self.driver.find_element(By.XPATH, "(//label[contains(normalize-space(),'Telefon')]/following-sibling::div/span)[1]").text.strip()
                            self.logger.log(message='Successfully scraped telephone_no field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='Error scraping telephone_no field.',
                                            category='ERROR', exception=e)   
                            
                        try:
                            self.ca.data['fax_number'] = self.driver.find_element(By.XPATH, "(//label[contains(normalize-space(),'Fax')]/following-sibling::div/span)[1]").text.strip()
                            self.logger.log(message='Successfully scraped fax_number field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='Error scraping fax_number field.',
                                            category='ERROR', exception=e)   

                
                        try:
                            email = self.driver.find_element(By.XPATH, "(//label[contains(normalize-space(),'E-Mail')]/following-sibling::div/span)[1]").text.strip()
                            if email and fn.is_valid_email(email):
                                self.ca.data['email'] = email
                            else:
                                self.ca.data['email'] = 'Refer Documents'
                            self.logger.log(message='Successfully scraped email field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='Error scraping email field.',
                                            category='ERROR', exception=e)

                        try:
                            self.ca.data['contact_person'] = self.driver.find_element(By.XPATH, "(//label[contains(normalize-space(),'Kontaktstelle')]/following-sibling::div/span)[1]").text.strip()
                            self.logger.log(message='Successfully scraped contact_person field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='Error scraping contact_person field.',
                                            category='ERROR', exception=e)                        




                    try:
                        self.ca.data['contractor_details'] = self.driver.find_element(By.XPATH,"(//label[contains(normalize-space(),'Offizielle Bezeichnung')]/following-sibling::div/span)[1]").text.strip() + f', {self.ca.data["org_address"]}'  # if add anything add here + str
                        self.logger.log(message='Successfully scraped contractor_details field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.ca.data['contractor_details'] = "Refer Document"
                        self.logger.log(message='No contractor_details field found set it to Refer Documents.',
                                        category='WARNING')
                        

                    try:
                        self.ca.data['description'] = self.driver.find_element(By.XPATH,"//div[normalize-space()='Art und Umfang der Leistung']/following-sibling::div[1]").text.strip()
                        self.logger.log(message='Successfully scraped description field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.ca.data['description'] = self.ca.data['title']
                        self.logger.log(message='Successfully scraped description field.',
                                        category='DEBUG')
                 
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
        global START_PAGE
        try:
            next_page_button = WebDriverWait(self.driver, timeout=5).until(
                EC.presence_of_element_located((By.XPATH, "//a[@id='nextPage' and @class='browseForward waitClick']"))
            )
            self.driver.execute_script("arguments[0].click();", next_page_button)
            START_PAGE += 1
            self.logger.log(message=f'Successfully move to page. {START_PAGE}',
                                        category='DEBUG')
            return True
        except Exception as e:
            self.logger.log(message=f'Error move to page. {START_PAGE}',
                                        category='CRITICAL', exception=e)
            return False

    
    def parse_date(self,row=None):
        global date_matched_retry, golbal_break
        try:
            published_date = WebDriverWait(row, timeout=15).until(
                    EC.presence_of_element_located((By.XPATH, "./td[1]"))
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
                            EC.presence_of_element_located((By.XPATH, "./td[6]/a"))
                        ).click()
            
            # Open the link in a new tab using JavaScript when href link found
            # self.driver.execute_script(f"window.open('{url}', '_blank');")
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
        self.ca.data['project_location'] = "Germany"
        self.ca.data['regions'] = "Western Europe, Europe"
        self.ca.data['funding_agency'] = "Self-Funded"

   
    def clean_data(self):
        # Cleaning data and additional formatting
        try:
            self.ca.cleanup(filler='', translate_fields=['org_address','contact_person','title','description']) #'tender_title','description'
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
        URL = 'https://www.dtvp.de/Center/common/project/search.do?method=showExtendedSearch&fromExternal=true#eyJjcHZDb2RlcyI6W10sImNvbnRyYWN0aW5nUnVsZXMiOlsiVk9MIiwiVk9CIiwiVlNWR1YiLCJTRUtUVk8iLCJPVEhFUiJdLCJwdWJsaWNhdGlvblR5cGVzIjpbIkV4UG9zdCJdLCJkaXN0YW5jZSI6MCwicG9zdGFsQ29kZSI6IiIsIm9yZGVyIjoiMCIsInBhZ2UiOiIxIiwic2VhcmNoVGV4dCI6IiIsInNvcnRGaWVsZCI6IlBST0pFQ1RfUFVCTElDQVRJT05fREFURV9MTkcifQ'
        CA_Scraper()
    except Exception as e:
        logger.log(message="Error while running script.",
                   category='ERROR', exception=e)