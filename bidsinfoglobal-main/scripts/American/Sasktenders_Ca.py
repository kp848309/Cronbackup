import time
import warnings
import logging
import re
import pytz
from deep_translator import GoogleTranslator
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from datetime import date, datetime, timedelta
from dateutil.relativedelta import relativedelta
from bidsinfoglobal import bigclass, functions as fn, output_json, logs, config


URL = "https://sasktenders.ca/content/public/Search.aspx"
WEB_URL_NAME = "Sasktenders_Ca"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = "%b %d, %Y %I:%M %p"
START_DAYS_AGO = 1
END_DAYS_AGO = 0
START_PAGE = 1


scrape_complete = False
scrape_retries = 1
date_matched_retry = 100 # if not any threshold match after 'date_matched_retry' script auto end
golbal_break = False
index_row = 1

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

        self.logger.log(f"Starting data fetching between dates {self.date_after_n_days(START_DAYS_AGO,'%b %d, %Y %I:%M %p')} to {self.date_after_n_days(END_DAYS_AGO,'%b %d, %Y %I:%M %p')}.",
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
            # self.handle_popup() # for handle the popup

            select_competition_status = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//select[@id='ContentPlaceHolder1_ddlStatusList']"))
            ).click()
            self.logger.log(message="click on select_competition_status.",category="INFO")

            click_on_open = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//select[@id='ContentPlaceHolder1_ddlStatusList']/option[normalize-space()='Open']"))
            ).click()
            self.logger.log(message="click on open option.",category="INFO")

            search_button = WebDriverWait(self.driver, timeout=3).until(
                EC.presence_of_element_located((By.XPATH, "//input[@id='ContentPlaceHolder1_btnSearch']"))
            ).click()
            self.logger.log(message="click on search button.",category="INFO")
            time.sleep(2)

        except Exception as e:
            self.logger.log(message="Advance search faild",
                            category='ERROR', exception=e)
        #page_count_setup
        self.select_page_count()
        time.sleep(15)

    def select_page_count(self):
        '''impliment this on serch setup'''
        try:
            page_option = WebDriverWait(self.driver, timeout=8).until(
                EC.presence_of_element_located((By.XPATH, "//select[@id='ContentPlaceHolder1_ddlSearchRowsDisplay']"))
            )
            page_option.click()
            WebDriverWait(page_option, timeout=8).until(
                EC.presence_of_element_located((By.XPATH, "//select[@id='ContentPlaceHolder1_ddlSearchRowsDisplay']/option[normalize-space()='Show 100 Competitions']"))
            ).click()
            self.logger.log(message="Update page par data limit to 100",
                            category='INFO')
            time.sleep(5)
        except Exception as e:
            self.logger.log(message="Error updateing page par data limit",
                            category='ERROR', exception=e)
            
    def parse_table(self):
        global scrape_retries, scrape_complete,golbal_break,index_row
        MAX_RETRIES = 2
        row_index = 0
        retries = MAX_RETRIES
        time.sleep(3)
        table_rows = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_all_elements_located((By.XPATH, "(//div[@id='ContentPlaceHolder1' and @class='HeaderAccordionPlusFormat'])"))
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
                # time.sleep(2)

                date_in_range = self.parse_date(row=table_rows[row_index])
                if date_in_range:
                    try:
                        self.td.data['tender_title'] = self.td.data['description'] =  table_rows[row_index].find_element(By.XPATH, "./table/tbody/tr/td[2]").text.strip()
                        self.logger.log(message='Successfully scraped tender_title field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping tender_title field.',
                                        category='ERROR', exception=e)

                    try:
                        self.td.data['authority_name'] = table_rows[row_index].find_element(By.XPATH, "./table/tbody/tr/td[3]").text.strip()
                        self.logger.log(message='Successfully scraped authority_name field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping authority_name field.',
                                        category='ERROR', exception=e) 

                    try:
                        self.td.data['tender_no'] = table_rows[row_index].find_element(By.XPATH, "./table/tbody/tr/td[4]").text.strip()
                        self.logger.log(message='Successfully scraped tender_no field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping tender_no field.',
                                        category='ERROR', exception=e) 

                    try:
                        closing_date = table_rows[row_index].find_element(By.XPATH, "./table/tbody/tr/td[6]").text.strip()
                        closing_date = closing_date.replace('CST','').replace("\n", ' ').strip()
                        # print(closing_date)
                        self.td.data['closing_date'] = fn.format_date(closing_date, EXISTING_DATE_FORMAT)
                        self.logger.log(message='Successfully scraped closing_date field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.td.data['closing_date'] = fn.date_after_n_months(6,fn.get_dwt()) #Use only if mentioned in the document
                        self.logger.log(message='Error scraping closing_date field.',
                                    category='ERROR', exception=e)             
                              

                    try:
                        click_view_more = table_rows[row_index].find_element(By.XPATH, "./table/tbody/tr/td[1]")
                        click_view_more.click()

                        if click_view_more:
                            try:
                                # Dynamic XPaths
                                address1_xpath = f"(//*[@id='ContentPlaceHolder1']/table/tbody/tr/td[2]/table/tbody/tr/td[3]/table/tbody/tr[2]/td)[{index_row}]"
                                address2_xpath = f"(//*[@id='ContentPlaceHolder1']/table/tbody/tr/td[2]/table/tbody/tr/td[3]/table/tbody/tr[3]/td)[{index_row}]"

                                # Scrape text from both XPaths
                                address1 = self.driver.find_element(By.XPATH, address1_xpath).text.strip()
                                address2 = self.driver.find_element(By.XPATH, address2_xpath).text.strip()

                                # Join both addresses into a single string
                                self.td.data['address'] = f"{address1} {address2}"

                                # Log success
                                self.logger.log(message='Successfully scraped and combined address fields.',
                                                category='DEBUG')

                            except Exception as e:
                                # Log failure
                                self.logger.log(message='Error scraping and combining address fields.',
                                                category='ERROR', exception=e)

                            try:
                                self.td.data['contact_person'] = self.driver.find_element(By.XPATH, f"(//*[@id='ContentPlaceHolder1']/table/tbody/tr/td[2]/table/tbody/tr/td[3]/table/tbody/tr[7]/td)[{index_row}]").text.strip()
                                self.logger.log(message='Successfully scraped contact_person field.',
                                                category='DEBUG')
                            except Exception as e:
                                self.logger.log(message='Error scraping contact_person field.',
                                                category='ERROR', exception=e)   

                            try:
                                telephone = self.driver.find_element(By.XPATH, f"(//*[@id='ContentPlaceHolder1']/table/tbody/tr/td[2]/table/tbody/tr/td[3]/table/tbody/tr[8]/td)[{index_row}]").text.strip()
                                telephone = telephone.strip().replace("Phone:", "")
                                self.td.data['telephone'] = telephone
                                self.logger.log(message='Successfully scraped telephone field.',
                                            category='DEBUG')
                            except Exception as e:
                                self.logger.log(message='Error scraping telephone field.',
                                                category='ERROR', exception=e) 

                            try:
                                self.td.data['email'] = self.driver.find_element(By.XPATH, f"(//*[@id='ContentPlaceHolder1']/table/tbody/tr/td[2]/table/tbody/tr/td[3]/table/tbody/tr[9]/td/span/a)[{index_row}]").text.strip()
                                self.logger.log(message='Successfully scraped email field.',
                                                category='DEBUG')
                            except Exception as e:
                                self.logger.log(message='Error scraping email field.',
                                                category='ERROR', exception=e)  


                            # try:
                            #     self.td.data['description'] = self.driver.find_element(By.XPATH, f"(//*[@id='ContentPlaceHolder1']/table/tbody/tr/td[2]/table/tbody/tr/td[1]/table/tbody/tr[5]/td)[{index_row}]").text.strip()
                            #     self.logger.log(message='Successfully scraped description field.',
                            #                     category='DEBUG')
                            # except Exception as e:
                            #     self.td.data['description'] = "Refer Documents"
                            #     self.logger.log(message='The description field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')

                    except Exception as e:
                        print("Error while clicking 'View More' or performing additional actions:", e) 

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
                index_row += 1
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
                    index_row += 1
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
        global index_row
        try:
            next_page_button = WebDriverWait(self.driver, timeout=5).until(
                EC.presence_of_element_located((By.XPATH, "//img[@id='ContentPlaceHolder1_imgNextPage']"))
            )
            self.driver.execute_script("arguments[0].click();", next_page_button)
            time.sleep(60)
            index_row = 1
            return True
        except:
            return False
        
    def parse_date(self,row=None):
        global date_matched_retry, golbal_break
        try:
            published_date = WebDriverWait(row, timeout=5).until(
                    EC.presence_of_element_located((By.XPATH, "./table/tbody/tr/td[5]"))
                ).text.replace('CST','').strip()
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
        except Exception as e:
            print("error",e)
            self.logger.log(message='Could not scrape original_published_date field.',
                            category='WARNING')
            return False
                
    def set_static_values(self):
        # Filling in static fields
        self.td.data['tender_type'] = "Live"
        self.td.data['documents'] = URL
        self.td.data['tender_competition'] = "Not-Specified"
        self.td.data['country'] = "Canada"
        self.td.data['regions'] = "Northern America, America"
        self.td.data['funding_agency'] = "Self-Funded"
        self.td.data['emd'] = "Refer Documents"
        self.td.data['estimated_cost'] = "Refer Documents"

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
    


class CA_Scraper:
    def __init__(self):
        self.total_scraped = 0
        self.pages_parsed = 0
        self.logger = logger

        # Ignoring all warnings from modules
        warnings.filterwarnings("ignore", category=FutureWarning)

        # Suppress all logs below ERROR level
        logging.basicConfig(level=logging.ERROR)

        self.logger.log(f"Starting data fetching between dates {self.date_after_n_days(START_DAYS_AGO,'%b %d, %Y %I:%M %p')} to {self.date_after_n_days(END_DAYS_AGO,'%b %d, %Y %I:%M %p')}.",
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
                self.driver = fn.init_chrome_driver(options_list=[])#'--headless','--ignore-certificate-errors','--allow-running-insecure-content','--disable-web-security','--log-level=3' ## when script final make it headless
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
            # self.handle_popup() # for handle the popup

            select_competition_status = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//select[@id='ContentPlaceHolder1_ddlStatusList']"))
            ).click()
            self.logger.log(message="click on select_competition_status.",category="INFO")

            click_on_awarded = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//select[@id='ContentPlaceHolder1_ddlStatusList']/option[normalize-space()='Awarded']"))
            ).click()
            self.logger.log(message="click on awarded option.",category="INFO")

            search_button = WebDriverWait(self.driver, timeout=3).until(
                EC.presence_of_element_located((By.XPATH, "//input[@id='ContentPlaceHolder1_btnSearch']"))
            ).click()
            self.logger.log(message="click on search button.",category="INFO")
            time.sleep(2)

        except Exception as e:
            self.logger.log(message="Advance search faild",
                            category='ERROR', exception=e)
        #page_count_setup
        self.select_page_count()
        time.sleep(15)

    def select_page_count(self):
        '''impliment this on serch setup'''
        try:
            page_option = WebDriverWait(self.driver, timeout=8).until(
                EC.presence_of_element_located((By.XPATH, "//select[@id='ContentPlaceHolder1_ddlSearchRowsDisplay']"))
            )
            page_option.click()
            WebDriverWait(page_option, timeout=8).until(
                EC.presence_of_element_located((By.XPATH, "//select[@id='ContentPlaceHolder1_ddlSearchRowsDisplay']/option[normalize-space()='Show 100 Competitions']"))
            ).click()
            self.logger.log(message="Update page par data limit to 100",
                            category='INFO')
            time.sleep(5)
        except Exception as e:
            self.logger.log(message="Error updateing page par data limit",
                            category='ERROR', exception=e)
            
    def parse_table(self):
        global scrape_retries, scrape_complete,golbal_break,index_row
        MAX_RETRIES = 2
        row_index = 0
        retries = MAX_RETRIES
        time.sleep(3)
        table_rows = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_all_elements_located((By.XPATH, "(//div[@id='ContentPlaceHolder1' and @class='HeaderAccordionPlusFormat'])"))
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
                        self.ca.data['title'] = self.td.data['description'] = table_rows[row_index].find_element(By.XPATH, "./table/tbody/tr/td[2]").text.strip()
                        self.logger.log(message='Successfully scraped title field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping title field.',
                                        category='ERROR', exception=e)

                    try:
                        self.ca.data['org_name'] = table_rows[row_index].find_element(By.XPATH, "./table/tbody/tr/td[3]").text.strip()
                        self.logger.log(message='Successfully scraped org_name field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping org_name field.',
                                        category='ERROR', exception=e)

                    try:
                        self.ca.data['tender_notice_no'] = table_rows[row_index].find_element(By.XPATH,"./table/tbody/tr/td[4]").text.strip()
                        self.logger.log(message='Successfully scraped tender_notice_no field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping tender_notice_no field.',
                                        category='ERROR', exception=e)


                    try:
                        self.ca.data['uid'] = table_rows[row_index].find_element(By.XPATH,"./table/tbody/tr/td[4]").text.strip()
                        self.logger.log(message='Successfully scraped uid field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping uid field.',
                                        category='ERROR', exception=e)        
                    try:
                        click_view_more = table_rows[row_index].find_element(By.XPATH, "./table/tbody/tr/td[1]")
                        click_view_more.click()
                        if click_view_more:
                            try:
                                address1_xpath = f"(//*[@id='ContentPlaceHolder1']/table/tbody/tr/td[2]/table/tbody/tr/td[3]/table/tbody/tr[2]/td)[{index_row}]"
                                address2_xpath = f"(//*[@id='ContentPlaceHolder1']/table/tbody/tr/td[2]/table/tbody/tr/td[3]/table/tbody/tr[3]/td)[{index_row}]"
                                
                                # Scrape text from both XPaths
                                address1 = self.driver.find_element(By.XPATH, address1_xpath).text.strip()
                                address2 = self.driver.find_element(By.XPATH, address2_xpath).text.strip()
                                address1 = address1.strip().replace("\n", "")
                                address2 = address2.strip().replace("\n", "")
                                self.ca.data['org_address'] = f"{address1} {address2}"

                                self.logger.log(message='Successfully scraped org_address field.',
                                                category='DEBUG')
                            except Exception as e:
                                self.logger.log(message='Error scraping org_address field.',
                                                category='ERROR', exception=e)
                                
                            try: 
                                telephone = self.driver.find_element(By.XPATH, f"(//*[@id='ContentPlaceHolder1']/table/tbody/tr/td[2]/table/tbody/tr/td[3]/table/tbody/tr[8]/td)[{index_row}]").text.strip()
                                telephone = telephone.strip().replace("Phone:", "")
                                self.ca.data['telephone_no'] = telephone
                                self.logger.log(message='Successfully scraped telephone_no field.',
                                                category='DEBUG')
                            except Exception as e:
                                self.logger.log(message='Error scraping telephone_no field.',
                                                category='ERROR', exception=e)   
                                
                            try:
                                fax_no= self.driver.find_element(By.XPATH, f"(//*[@id='ContentPlaceHolder1']/table/tbody/tr/td[2]/table/tbody/tr/td[3]/table/tbody/tr[4]/td)[{index_row}]").text.strip()
                                fax_no = fax_no.replace("Fax:","")
                                self.ca.data['fax_number'] = fax_no
                                self.logger.log(message='Successfully scraped fax_number field.',
                                                category='DEBUG')
                            except Exception as e:
                                self.ca.data['fax_number'] = "Refer Documents"
                                self.logger.log(message='The fax_number field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')   
            
                            try:
                                self.ca.data['email'] = self.driver.find_element(By.XPATH, f"(//*[@id='ContentPlaceHolder1']/table/tbody/tr/td[2]/table/tbody/tr/td[3]/table/tbody/tr[9]/td/span/a)[{index_row}]").text.strip()
                                self.logger.log(message='Successfully scraped email field.',
                                                category='DEBUG')
                            except Exception as e:
                                self.logger.log(message='Error scraping email field.',
                                                category='ERROR', exception=e)

                            try:
                                self.ca.data['contact_person'] = self.driver.find_element(By.XPATH, f"(//*[@id='ContentPlaceHolder1']/table/tbody/tr/td[2]/table/tbody/tr/td[3]/table/tbody/tr[7]/td)[{index_row}]").text.strip()
                                self.logger.log(message='Successfully scraped contact_person field.',
                                                category='DEBUG')
                            except Exception as e:
                                self.logger.log(message='Error scraping contact_person field.',
                                                category='ERROR', exception=e)                        
                                
                            # try:
                            #     self.ca.data['description'] = table_rows[row_index].find_element(By.XPATH, f"(//*[@id='ContentPlaceHolder1']/table/tbody/tr/td[2]/table/tbody/tr/td[1]/table/tbody/tr[5]/td)[{index_row}]").text.strip()
                            #     self.logger.log(message='Successfully scraped description field.',
                            #                     category='DEBUG')
                            # except Exception as e:
                            #     self.ca.data['description'] = "Refer Documents"
                            #     self.logger.log(message='The description field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')
                            
                            try:
                                contractor_details1 = self.driver.find_element(By.XPATH, f"//div[@style='height: auto; overflow: auto; display: block; opacity: 1;']//th[contains(.,'Award Details')]/ancestor::tr/following-sibling::tr[1]/td").text.strip()
                                contractor_details2 = self.driver.find_element(By.XPATH, f"//div[@style='height: auto; overflow: auto; display: block; opacity: 1;']//th[contains(.,'Award Details')]/ancestor::tr/following-sibling::tr[2]/td").text.strip()
                                self.ca.data['contractor_details'] = f"{contractor_details1}, {contractor_details2}"
                                self.logger.log(message='Successfully scraped contractor_details field.',
                                                category='DEBUG')
                            except Exception as e:
                                self.ca.data['contractor_details'] = "Refer Documents"
                                self.logger.log(message='The contractor_details field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING') 
                            

                    except Exception as e:
                        print("Error while clicking 'View More' or performing additional actions:", e)     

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
                index_row += 1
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
                    index_row += 1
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
        global index_row
        try:
            next_page_button = WebDriverWait(self.driver, timeout=5).until(
                EC.presence_of_element_located((By.XPATH, "//img[@id='ContentPlaceHolder1_imgNextPage']"))
            )
            self.driver.execute_script("arguments[0].click();", next_page_button)
            time.sleep(60)
            index_row = 1
            return True
        except:
            return False
        
    def parse_date(self,row=None):
        global date_matched_retry, golbal_break
        try:
            published_date = WebDriverWait(row, timeout=5).until(
                    EC.presence_of_element_located((By.XPATH, "./table/tbody/tr/td[6]"))
                ).text.replace('CST','').strip()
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
        except Exception as e:
            print("error", e)
            self.logger.log(message='Could not scrape original_published_date field.',
                            category='WARNING')
            return False
                
    def set_static_values(self):
        # Filling in static fields
        self.ca.data['documents'] = URL
        self.ca.data['project_location'] = "Canada"
        self.ca.data['regions'] = "Northern America, America"
        self.ca.data['funding_agency'] = "Self-Funded"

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
    

    


if __name__ == '__main__':
    try:
        Scraper()
        SCRIPT_NAME = "CA_" + WEB_URL_NAME
        golbal_break = False
        date_matched_retry = 100
        index_row = 1
        CA_Scraper()
    except Exception as e:
        logger.log(message="Error while running script.",
                   category='ERROR', exception=e)