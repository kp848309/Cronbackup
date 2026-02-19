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


URL = "https://www.commbuys.com/bso/view/search/external/advancedSearchBid.xhtml?openBids=true"
WEB_URL_NAME = "Commbuys_Massac_US"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = "%m/%d/%Y %I:%M:%S %p"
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
                self.logger.log(message=f"Webpage loaded successfully.",
                                category='INFO')
            except Exception as e:
                scrape_retries -= 1
                self.logger.log(message="Page could not be loaded. TERMINATING SCRIPT.",
                                category='CRITICAL', exception=e)

            # self.search_setup()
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
    
    
    def goto_next_page(self):
        try:
            next_page_button = WebDriverWait(self.driver, timeout=5).until(
                EC.presence_of_element_located((By.XPATH, "(//a[@class='ui-paginator-next ui-state-default ui-corner-all'])[1]"))
            )
            self.driver.execute_script("arguments[0].click();", next_page_button)
            return True
        except:
            return False

       
    def parse_table(self):
        global scrape_retries, scrape_complete,golbal_break
        MAX_RETRIES = 2
        row_index = 0
        retries = MAX_RETRIES
        time.sleep(9)
        table_rows = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_all_elements_located((By.XPATH, "//div[@class='ui-datatable-tablewrapper']//tbody/tr"))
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
                self.td.data['documents'] = url =WebDriverWait(table_rows[row_index], timeout=10).until(EC.presence_of_element_located((By.XPATH, "./td[1]/a"))).get_attribute('href')

                try:
                    self.td.data['tender_no'] =  table_rows[row_index].find_element(By.XPATH, "./td[1]/a").text.strip()
                    self.logger.log(message='Successfully scraped tender_no field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping tender_no field.',
                                    category='ERROR', exception=e)      
                        
                        
                # incase data in first page table use table_rows[row_index] instend of self.driver

                details_page = self.tander_details_page(url=url)

                '''change the below code to based on main page and the details page data available'''
                # time.sleep(2)

                date_in_range = self.parse_date()
                if date_in_range:
                    try:
                        self.td.data['authority_name'] = WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, '//td[normalize-space()="Organization:"]/following-sibling::td'))).text.strip()
                        self.logger.log(message='Successfully scraped authority_name field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping authority_name field.',
                                        category='ERROR', exception=e)
                        
                    try:
                        try:
                            personal = self.driver.find_element(By.XPATH, '//td[normalize-space()="Ship-to Address:"]/following-sibling::td[1]').text.strip()
                        except:
                            personal = self.driver.find_element(By.XPATH, '//td[normalize-space()="Ship-to Address:"]/following-sibling::td[3]').text.strip()

                        self.td.data['address'] = self.extract_address(personal)  # if add anything add here + str
                        self.td.data['telephone'] = self.get_phone_number(personal)  # if add anything add here + str
                        self.td.data['email'] = self.get_email(personal)  # if add anything add here + str
                        self.td.data['fax_number'] = self.get_fax_from_string(personal)  # if add anything add here + str
                        self.logger.log(message='Successfully scraped address, telephone, email, fax_number field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping address, telephone, email, fax_number field.',
                                        category='ERROR', exception=e)
                                                             
                    try:
                        self.td.data['contact_person'] = self.driver.find_element(By.XPATH, '//td[normalize-space()="Purchaser:"]/following-sibling::td[1]').text.strip()
                        self.logger.log(message='Successfully scraped contact_person field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping contact_person field.',
                                        category='ERROR', exception=e)                        


                    try:
                        self.td.data['tender_title'] = self.driver.find_element(By.XPATH, '//td[normalize-space()="Description:"]/following-sibling::td[1]').text.strip()
                        self.logger.log(message='Successfully scraped tender_title field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping tender_title field.',
                                        category='ERROR', exception=e)                    
                        
                    try:
                        self.td.data['description'] = self.driver.find_element(By.XPATH, '//td[normalize-space()="Bulletin Desc:"]/following-sibling::td[1]').text.strip()
                        self.logger.log(message='Successfully scraped description field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping description field.',
                                        category='ERROR', exception=e)                    


                    try:
                        closing_date = self.driver.find_element(By.XPATH, '//td[normalize-space()="Bid Opening Date:"]/following-sibling::td[1]').text.strip()
                        self.td.data['closing_date'] = fn.format_date(closing_date, EXISTING_DATE_FORMAT)
                        self.logger.log(message='Successfully scraped closing_date field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.td.data['closing_date'] = fn.date_after_n_months(6,fn.get_dwt()) #Use only if mentioned in the document
                        self.logger.log(message='Error scraping closing_date field.',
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
                # self.backpage_setup()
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


   
    def parse_date(self,row=None):
        global date_matched_retry, golbal_break
        try:
            published_date = WebDriverWait(self.driver, timeout=5).until(
                    EC.presence_of_element_located((By.XPATH, '//td[normalize-space()="Available Date :"]/following-sibling::td[1]'))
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
        self.td.data['tender_competition'] = "Not-Specified"
        self.td.data['country'] = "United States"
        self.td.data['emd'] = "Refer Documents"
        self.td.data['estimated_cost'] = "Refer Documents"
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
    
    
    def get_email(self,text):
        # Regular expression pattern to match email addresses
        email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
        # Search for the first match in the text
        match = re.search(email_pattern, text)
        # Return the matched email if found
        return match.group(0) if match else 'Refer Documents'

      
    def get_phone_number(self,input_string):
        # Regular expression to match phone numbers with optional extension
        phone_pattern = r"Phone:\s*\(?(\d{3})\)?[-.\s]*(\d{3})[-.\s]*(\d{4})(?:\s*Ext\.\s*(\d+))?"
        
        # Search for the pattern
        match = re.search(phone_pattern, input_string)
        
        if match:
            # Extract and format the phone number and extension
            area_code = match.group(1)
            prefix = match.group(2)
            line_number = match.group(3)
            extension = match.group(4)
            
            phone_number = f"({area_code}) {prefix}-{line_number}"
            if extension:
                phone_number += f" Ext. {extension}"
            
            return phone_number
        else:
            return 'Refer Documents'

    
    def extract_address(self,text):
        # Regular expression pattern to extract address-related lines
        address_pattern = re.compile(r'^(.*?)\n(.*?)\n(.*?,\s.*?\d{5})', re.MULTILINE)
        match = address_pattern.search(text)
        
        if match:
            # Extract and join the lines of the address
            address = f"{match.group(1)}\n{match.group(2)}\n{match.group(3)}"
            return address + ', US'
        else:
            return 'Refer Documents'
    
    
    def get_fax_from_string(self,input_string):
        # Regular expression to find FAX numbers
        fax_pattern = r'\bFAX:\s*\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b'
        
        # Search for the FAX pattern in the input string
        match = re.search(fax_pattern, input_string, re.IGNORECASE)
        
        if match:
            # Extract just the number from the matched FAX text
            fax_number = re.sub(r'FAX:\s*', '', match.group(), flags=re.IGNORECASE).strip()
            return fax_number
        return 'Refer Documents'
    
class CA_Scraper:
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
            page_option = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, '//select[@id="bidSearchForm:status"]'))
            )
           # Create Select object from the dropdown element
            select = Select(page_option)
            
            # Select the option with value '50'
            select.select_by_value("2BPO")
            time.sleep(5)

            search_button = self.driver.find_element(By.XPATH, '//span[normalize-space()="Search"]').click()
            self.logger.log(message='Successfully done search_setup.',
                                    category='DEBUG')
        except Exception as e:
            self.logger.log(message="Error updateing page par data limit",
                            category='ERROR', exception=e)
              
    def goto_next_page(self):
        try:
            next_page_button = WebDriverWait(self.driver, timeout=5).until(
                EC.presence_of_element_located((By.XPATH, "(//a[@class='ui-paginator-next ui-state-default ui-corner-all'])[1]"))
            )
            self.driver.execute_script("arguments[0].click();", next_page_button)
            self.logger.log(message='Successfully goto next_page.',
                                    category='DEBUG')
            return True
        except:
            return False

       
    def parse_table(self):
        global scrape_retries, scrape_complete,golbal_break
        MAX_RETRIES = 2
        row_index = 0
        retries = MAX_RETRIES
        time.sleep(10)
        table_rows = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_all_elements_located((By.XPATH, "//div[@class='ui-datatable-tablewrapper']//tbody/tr"))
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
                self.ca.data['documents'] = url =WebDriverWait(table_rows[row_index], timeout=10).until(EC.presence_of_element_located((By.XPATH, "./td[1]/a"))).get_attribute('href')

                try:
                    self.ca.data['tender_notice_no'] =self.ca.data['uid']= table_rows[row_index].find_element(By.XPATH,"./td[1]/a").text.strip()
                    self.logger.log(message='Successfully scraped tender_notice_no, uid field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping tender_notice_no, uid field.',
                                    category='ERROR', exception=e)
                        
                try:
                    self.ca.data['contact_person'] = table_rows[row_index].find_element(By.XPATH, "./td[6]").text.strip()
                    self.logger.log(message='Successfully scraped contact_person field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping contact_person field.',
                                    category='ERROR', exception=e)                        
               
                try:
                    self.ca.data['contractor_details'] = table_rows[row_index].find_element(By.XPATH,"./td[10]").text.replace('Awarded Vendor(s)','').strip()
                    self.logger.log(message='Successfully scraped contractor_details field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping contractor_details field.',
                                    category='ERROR', exception=e)
                        

                details_page = self.tander_details_page(url=url)

                '''change the below code to based on main page and the details page data available'''
                time.sleep(2)

                date_in_range = self.parse_date(row=table_rows[row_index])
                if date_in_range:
                    try:
                        self.ca.data['org_name'] = WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, '//td[normalize-space()="Organization:"]/following-sibling::td'))).text.strip()
                        self.logger.log(message='Successfully scraped org_name field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping org_name field.',
                                        category='ERROR', exception=e)

                    try:
                        try:
                            personal = self.driver.find_element(By.XPATH, '//td[normalize-space()="Ship-to Address:"]/following-sibling::td[1]').text.strip()
                        except:
                            personal = self.driver.find_element(By.XPATH, '//td[normalize-space()="Ship-to Address:"]/following-sibling::td[3]').text.strip()

                        self.ca.data['org_address'] = self.extract_address(personal)  # if add anything add here + str
                        self.ca.data['telephone_no'] = self.get_phone_number(personal)  # if add anything add here + str
                        self.ca.data['email'] = self.get_email(personal)  # if add anything add here + str
                        self.ca.data['fax_number'] = self.get_fax_from_string(personal)  # if add anything add here + str
                        self.logger.log(message='Successfully scraped address, telephone_no, email, fax_number field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping org_address, telephone_no, email, fax_number field.',
                                        category='ERROR', exception=e)
                           

                        

                    try:
                        self.ca.data['title'] = self.ca.data['description'] =self.driver.find_element(By.XPATH, '//td[normalize-space()="Description:"]/following-sibling::td[1]').text.strip()
                        self.logger.log(message='Successfully scraped title, description field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping title, description field.',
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


   
    def parse_date(self,row=None):
        global date_matched_retry, golbal_break
        try:
            published_date = WebDriverWait(self.driver, timeout=5).until(
                    EC.presence_of_element_located((By.XPATH, '//td[normalize-space()="Available Date :"]/following-sibling::td[1]'))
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
        self.ca.data['project_location'] = "United States"
        self.ca.data['funding_agency'] = "Self-Funded"
        self.ca.data['regions'] = "Northern America, America"
 

    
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
    
    
    def get_email(self,text):
        # Regular expression pattern to match email addresses
        email_pattern = r'[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}'
        # Search for the first match in the text
        match = re.search(email_pattern, text)
        # Return the matched email if found
        return match.group(0) if match else 'Refer Documents'

      
    def get_phone_number(self,input_string):
        # Regular expression to match phone numbers with optional extension
        phone_pattern = r"Phone:\s*\(?(\d{3})\)?[-.\s]*(\d{3})[-.\s]*(\d{4})(?:\s*Ext\.\s*(\d+))?"
        
        # Search for the pattern
        match = re.search(phone_pattern, input_string)
        
        if match:
            # Extract and format the phone number and extension
            area_code = match.group(1)
            prefix = match.group(2)
            line_number = match.group(3)
            extension = match.group(4)
            
            phone_number = f"({area_code}) {prefix}-{line_number}"
            if extension:
                phone_number += f" Ext. {extension}"
            
            return phone_number
        else:
            return 'Refer Documents'

    
    def extract_address(self,text):
        # Regular expression pattern to extract address-related lines
        address_pattern = re.compile(r'^(.*?)\n(.*?)\n(.*?,\s.*?\d{5})', re.MULTILINE)
        match = address_pattern.search(text)
        
        if match:
            # Extract and join the lines of the address
            address = f"{match.group(1)}\n{match.group(2)}\n{match.group(3)}"
            return address + ', US'
        else:
            return 'Refer Documents'
    
    
    def get_fax_from_string(self,input_string):
        # Regular expression to find FAX numbers
        fax_pattern = r'\bFAX:\s*\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b'
        
        # Search for the FAX pattern in the input string
        match = re.search(fax_pattern, input_string, re.IGNORECASE)
        
        if match:
            # Extract just the number from the matched FAX text
            fax_number = re.sub(r'FAX:\s*', '', match.group(), flags=re.IGNORECASE).strip()
            return fax_number
        return 'Refer Documents'
  

if __name__ == '__main__':
    try:
        # Scraper()
        SCRIPT_NAME = "CA_" + WEB_URL_NAME
        URL='https://www.commbuys.com/bso/view/search/external/advancedSearchBid.xhtml'
        scrape_retries = 1
        golbal_break = False
        scrape_complete = False
        CA_Scraper()
    except Exception as e:
        logger.log(message="Error while running script.",
                   category='ERROR', exception=e)