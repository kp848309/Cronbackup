import time
import warnings
import logging

from deep_translator import GoogleTranslator
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from datetime import date, datetime, timedelta
from dateutil.relativedelta import relativedelta
from bidsinfoglobal import bigclass, functions as fn, output_json, logs, config


URL = "https://etender.cpwd.gov.in/"
WEB_URL_NAME = "CPWD_IN"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = "%d/%m/%Y %H:%M"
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
            '--no-sandbox','--disable-dev-shm-usage'])#'--headless' ## when script final make it headless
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
            self.handle_popup() # for handle the popup

            try:
                kind_attention_button = WebDriverWait(self.driver, timeout=10).until(
                    EC.presence_of_element_located((By.XPATH, "//button[@id='btnmodalclose']"))
                ).click()
                self.logger.log(message="click on kind attention popup box",category="INFO")
            except:
                self.logger.log(message="No kind attention popup box",category="INFO")
                pass

            all_new_tanders = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//a[@id='a_TenderswithinOneday3']"))
            ).click()
            self.logger.log(message="click on New Tanders all button",category="INFO")

            select_date_criatearea = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//select[@id='dtBidClosingselect1']"))
            )
            self.driver.execute_script("arguments[0].click();", select_date_criatearea)  
            # select_date_criatearea.click()
            select = Select(select_date_criatearea)  #Select object from the dropdown element
            select.select_by_value("110") 
            
            # select_tpd = select_date_criatearea.find_element(By.XPATH, "//option[@value='110']").click()
            self.logger.log(message="select date criate area",category="INFO")


            if START_DAYS_AGO==END_DAYS_AGO:
                start_day_ago = START_DAYS_AGO+1 
            else:
                start_day_ago = START_DAYS_AGO

            try:
                start_date = WebDriverWait(self.driver, timeout=10).until(
                    EC.presence_of_element_located((By.XPATH, "//input[@id='dtPublishedDateFrom']"))
                ).send_keys(self.date_after_n_days(start_day_ago,"%d/%m/%Y"))
                self.logger.log(message="click on start_date button and add start_date",category="INFO")
                time.sleep(2)
            except:
                print("start date not found")
                self.logger.log(message="start date not found",category="INFO")

            end_date = WebDriverWait(self.driver, timeout=3).until(
                EC.presence_of_element_located((By.XPATH, "//input[@id='dtPublishedDateTo']"))
            ).send_keys(self.date_after_n_days(END_DAYS_AGO,"%d/%m/%Y"))
            self.logger.log(message="click on end_date button and add end_date",category="INFO")

            apply_button = WebDriverWait(self.driver, timeout=3).until(
                EC.presence_of_element_located((By.XPATH, "//input[@id='searchTender']"))
            ).click()
            self.logger.log(message="click on search button",category="INFO")
            time.sleep(3)


        except Exception as e:
            self.logger.log(message="Advance search faild",
                            category='ERROR', exception=e)
        #page_count_setup
        self.select_page_count()

    def handle_popup(self):
        try:
            time.sleep(3)
            # Switch to the alert and accept it
            alert = self.driver.switch_to.alert
            self.logger.log(message="Alert box poped up",category="INFO")
            alert.accept()  # This clicks "OK"
            self.logger.log(message="Close the Alert box",category="INFO")
            return
        except:
            self.logger.log(message="No Alert box is present",category="INFO")
            return


    def select_page_count(self):
        '''impliment this on serch setup'''
        try:
            page_option = WebDriverWait(self.driver, timeout=8).until(
                EC.presence_of_element_located((By.XPATH, "//select[@name='awardedDataTable_length']"))
            )
            page_option.click()
            WebDriverWait(page_option, timeout=8).until(
                EC.presence_of_element_located((By.XPATH, "./option[@value='100']"))
            ).click()
            self.logger.log(message="Update page par data limit to 100",
                            category='INFO')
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
            EC.presence_of_all_elements_located((By.XPATH, "//table[@id='awardedDataTable']/tbody/tr"))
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

                try:
                    self.td.data['tender_no'] =  table_rows[row_index].find_element(By.XPATH, "./td[2]").text.strip()
                    self.logger.log(message='Successfully scraped tender_no field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping tender_no field.',
                                    category='ERROR', exception=e) 
                                          
                try:
                    self.td.data['emd'] =  table_rows[row_index].find_element(By.XPATH, "./td[6]").text.replace('₹','').replace(',','').strip()
                    if self.td.data['emd'] == 'N/A' or self.td.data['emd'] == '0':
                        self.td.data['emd'] = 'Refer Documents'
                    self.logger.log(message='Successfully scraped emd field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping emd field.',
                                    category='ERROR', exception=e)
                                    
                try:
                    self.td.data['estimated_cost'] =  table_rows[row_index].find_element(By.XPATH, "./td[5]").text.replace('INR','').replace(',','').strip()
                    if self.td.data['estimated_cost'] == 'N/A' or self.td.data['estimated_cost'] == '0':
                        self.td.data['estimated_cost'] = 'Refer Documents'
                    self.logger.log(message='Successfully scraped emestimated_cost field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping estimated_cost field.',
                                    category='ERROR', exception=e)
                    
                      
                # Collecting fields that are available in table and #move to details page

                details_page = self.tander_details_page(row=table_rows[row_index])

                '''change the below code to based on main page and the details page data available'''

                date_in_range = self.parse_date(row=self.driver)
                if date_in_range:        
                    try:
                        address = self.driver.find_element(By.XPATH, "//span[@id='VTMSBodyContent_lblAddressValue']").text.strip()
                        self.td.data['address'] = address + ', India'  # if add anything add here + str
                        self.logger.log(message='Successfully scraped address field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping address field.',
                                        category='ERROR', exception=e)
                        
                    try:
                        self.td.data['telephone'] = self.driver.find_element(By.XPATH, "//span[@id='VTMSBodyContent_lblContactDetailsValue']").text.strip()
                        self.logger.log(message='Successfully scraped telephone field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping telephone field.',
                                        category='ERROR', exception=e)   
                   
                    try:
                        email = self.driver.find_element(By.XPATH, "//span[@id='VTMSBodyContent_lblsEMailValue']").text.strip()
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
                        self.td.data['contact_person'] = self.driver.find_element(By.XPATH, "//span[@id='VTMSBodyContent_lblBidOpeningAuthorityValue']").text.strip()
                        self.logger.log(message='Successfully scraped contact_person field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping contact_person field.',
                                        category='ERROR', exception=e)                        

                    try:
                        self.td.data['tender_title'] = self.driver.find_element(By.XPATH, "//span[@id='lblNameWorkMaterialValue']").text.strip()
                        self.td.data['description'] =self.td.data['tender_title']
                        self.logger.log(message='Successfully scraped tender_title and description field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping tender_title field.',
                                        category='ERROR', exception=e)                    
                         
                    try:
                        closing_date = self.driver.find_element(By.XPATH, "(//span[@id='lblBidSubmissionClosingDateValue'])[2]").text.strip()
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
                EC.presence_of_element_located((By.XPATH, "//a[@class='paginate_button next']"))
            ) #.click()
            self.driver.execute_script("arguments[0].click();", next_page_button)
            return True
        except:
            return False
        
    def parse_date(self,row=None):
        global date_matched_retry, golbal_break
        try:
            published_date = WebDriverWait(row, timeout=7).until(
                    EC.presence_of_element_located((By.XPATH, "(//span[@id='lblTenderPublishedDateValue'])[1]"))
                ).text.strip()
            published_date = fn.format_date(published_date, EXISTING_DATE_FORMAT)
            in_range = fn.is_date_within_threshold(published_date, START_DAYS_AGO, END_DAYS_AGO)
            if in_range == -1 and date_matched_retry > 250:
                date_matched_retry = 250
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
            
    def tander_details_page(self,row=None,retries=2):
        try:
            tander_details_link = WebDriverWait(row, timeout=5).until(
                            EC.presence_of_element_located((By.XPATH, "./td[9]/a[1]"))
                        ).click()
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
        self.td.data['country'] = "India"
        self.td.data['regions'] = "South Asia, SAARC, Asia, Asia Pacific"
        self.td.data['funding_agency'] = "Self-Funded"
        self.td.data['authority_name'] = "Central Public Works Department"
        self.td.data['documents'] = URL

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



class ScraperCorrigendum:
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
            '--no-sandbox','--disable-dev-shm-usage'])#'--headless' ## when script final make it headless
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
            self.handle_popup() # for handle the popup

            try:
                kind_attention_button = WebDriverWait(self.driver, timeout=10).until(
                    EC.presence_of_element_located((By.XPATH, "//button[@id='btnmodalclose']"))
                ).click()
                self.logger.log(message="click on kind attention popup box",category="INFO")
            except:
                self.logger.log(message="No kind attention popup box",category="INFO")
                pass

            corrigendum_button = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//a[@id='a_CorrigendumMore1']"))
            ).click()
            self.logger.log(message="click on New corrigendum 24 button",category="INFO")

        except Exception as e:
            self.logger.log(message="Advance search faild",
                            category='ERROR', exception=e)
        #page_count_setup
        # self.select_page_count()

    def handle_popup(self):
        try:
            time.sleep(3)
            # Switch to the alert and accept it
            alert = self.driver.switch_to.alert
            self.logger.log(message="Alert box poped up",category="INFO")
            alert.accept()  # This clicks "OK"
            self.logger.log(message="Close the Alert box",category="INFO")
        except:
            self.logger.log(message="No Alert box is present",category="INFO")
            return

    def parse_table(self):
        global scrape_retries, scrape_complete,golbal_break
        MAX_RETRIES = 2
        row_index = 0
        retries = MAX_RETRIES
        time.sleep(3)
        table_rows1 = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_all_elements_located((By.XPATH, "//table[@id='pagetable14']/tbody/tr"))
        )

        # Parsing through all rows in the current page
        while row_index < len(table_rows1):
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

                table_rows = WebDriverWait(self.driver, timeout=15).until(
                    EC.presence_of_all_elements_located((By.XPATH, "//table[@id='pagetable14']/tbody/tr"))
                )
                try:
                    self.td.data['tender_title'] = table_rows[row_index].find_element(By.XPATH, "./td[3]").text.strip()
                    self.td.data['description'] =self.td.data['tender_title']
                    self.logger.log(message='Successfully scraped tender_title and description field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping tender_title field.',
                                    category='ERROR', exception=e)   
                     
                try:
                    self.td.data['tender_no'] =  table_rows[row_index].find_element(By.XPATH, "./td[2]").text.strip()
                    self.logger.log(message='Successfully scraped tender_no field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping tender_no field.',
                                    category='ERROR', exception=e) 
                                          
                try:
                    self.td.data['emd'] =  table_rows[row_index].find_element(By.XPATH, "./td[8]").text.replace('₹','').replace(',','').strip()
                    if self.td.data['emd'] == 'N/A' or self.td.data['emd'] == '0':
                        self.td.data['emd'] = 'Refer Documents'
                    self.logger.log(message='Successfully scraped emd field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping emd field.',
                                    category='ERROR', exception=e)
                                    

                    
                      
                # Collecting fields that are available in table and #move to details page

                details_page = self.tander_details_page(row=table_rows[row_index])

                '''change the below code to based on main page and the details page data available'''

                date_in_range = self.parse_date(row=self.driver)
                if date_in_range:   
                    try:
                        self.td.data['estimated_cost'] =  self.driver.find_element(By.XPATH, "//span[@class='customTextfield TextNormal']").text.replace('₹','').replace(',','').strip()
                        if self.td.data['estimated_cost'] == 'N/A' or self.td.data['estimated_cost'] == '0':
                            self.td.data['estimated_cost'] = 'Refer Documents'
                        self.logger.log(message='Successfully scraped emestimated_cost field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping estimated_cost field.',
                                        category='ERROR', exception=e)
                                 
                    try:
                        closing_date = self.driver.find_element(By.XPATH, "//body[1]/div[1]/div[1]/form[1]/div[1]/div[1]/div[1]/div[1]/div[2]/div[1]/table[1]/tbody[1]/tr[5]/td[2]").text.strip()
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
                row_index += 1
                retries = MAX_RETRIES
                self.backpage_setup()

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

    def backpage_setup(self,row=None):
        '''go to backpage code'''
        try:
            back_button = WebDriverWait(self.driver, timeout=8).until(
                EC.presence_of_element_located((By.XPATH, "//input[@id='back']"))
            ).click()
            self.logger.log(message="Successfully click back page button.",
                            category='INFO')
        except Exception as e:
            self.logger.log(message="Error on back page setup",
                            category='ERROR', exception=e)
            
    def goto_next_page(self):
        try:
            next_page_button = WebDriverWait(self.driver, timeout=5).until(
                EC.presence_of_element_located((By.XPATH, "//a[@class='paginate_button next']"))
            ) #.click()
            self.driver.execute_script("arguments[0].click();", next_page_button)
            return True
        except:
            return False
        
    def parse_date(self,row=None):
        global date_matched_retry, golbal_break
        try:
            published_date = WebDriverWait(row, timeout=7).until(
                    EC.presence_of_element_located((By.XPATH, "//table[@id='table1']/tbody/tr/td[4]"))
                ).text.strip()
            published_date = fn.format_date(published_date, EXISTING_DATE_FORMAT)
            in_range = fn.is_date_within_threshold(published_date, START_DAYS_AGO, END_DAYS_AGO)
            if in_range == -1 and date_matched_retry > 250:
                date_matched_retry = 250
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
            
    def tander_details_page(self,row=None,retries=2):
        try:
            tander_details_link = WebDriverWait(row, timeout=5).until(
                            EC.presence_of_element_located((By.XPATH, "./td[9]/a[1]"))
                        ).click()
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
        self.td.data['country'] = "India"
        self.td.data['regions'] = "South Asia, SAARC, Asia, Asia Pacific"
        self.td.data['funding_agency'] = "Self-Funded"
        self.td.data['authority_name'] = "Central Public Works Department"
        self.td.data['documents'] = URL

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



if __name__ == '__main__':
    try:
        Scraper()
        ScraperCorrigendum()
    except Exception as e:
        logger.log(message="Error while running script.",
                   category='ERROR', exception=e)