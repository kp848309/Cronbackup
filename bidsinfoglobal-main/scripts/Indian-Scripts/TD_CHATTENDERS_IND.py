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


URL = "https://eproc.cgstate.gov.in/CHEPS/security/getSignInAction.do"
WEB_URL_NAME = "CHATTENDERS_IND"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = '%d %b, %Y %I:%M:%S %p IST'
START_DAYS_AGO = 1
END_DAYS_AGO = 0
START_PAGE = 1
scrape_complete = False
scrape_retries = 3
date_matched_retry = 100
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
            '--no-sandbox','--disable-dev-shm-usage'])#'--headless'
                self.driver.maximize_window()
                self.logger.log(message=f"Initialized chromedriver.",
                                category='INFO')
            except Exception as e:
                self.logger.log(message="Chromedriver could not be initialized. TERMINATING SCRIPT.",
                                category='CRITICAL', exception=e)

            # Loading website
            try:
                if golbal_break == True:
                    self.logger.log(message='Fatched Data within the Published Date',
                                category='INFO')
                    return
                fn.load_page(self.driver, url=URL)
                self.logger.log(message=f"Webpage loaded successfully.",
                                category='INFO')
            except Exception as e:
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
            advance_search_button = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//input[@value='Advanced Search']"))
            ).click()
            self.logger.log(message="click on advance search button",category="INFO")

            # start_date = WebDriverWait(self.driver, timeout=3).until(
            #     EC.presence_of_element_located((By.XPATH, "//input[@id='dtTenderOpening1']"))
            # ).send_keys(self.date_after_n_days(START_DAYS_AGO,"%d/%m/%Y"))
            # self.logger.log(message="click on start_date button and add start_date",category="INFO")
            # time.sleep(2)

            # end_date = WebDriverWait(self.driver, timeout=3).until(
            #     EC.presence_of_element_located((By.XPATH, "//input[@id='dtTenderOpening2']"))
            # ).send_keys(self.date_after_n_days(END_DAYS_AGO,"%d/%m/%Y"))
            # self.logger.log(message="click on end_date button and add end_date",category="INFO")

            # apply_button = WebDriverWait(self.driver, timeout=3).until(
            #     EC.presence_of_element_located((By.XPATH, "//div[@class='dinline vBottom pl10']//input[@id='searchTender']"))
            # ).click()
            # self.logger.log(message="click on apply button",category="INFO")
            # time.sleep(2)

            #solve captcha if find
            captcha = self.captcha_solve()

        except Exception as e:
            self.logger.log(message="Advance search faild",
                            category='ERROR', exception=e)
        #page_count_setup
        # self.select_page_count()

    def captcha_solve(self):
        try:
            captcha = WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "//font[@color='blue']"))).text
            self.logger.log(message='Captcha read Successfully.',
                            category='DEBUG')
            input_captcha = WebDriverWait(self.driver, timeout=3).until(EC.presence_of_element_located((By.XPATH, "//input[@name='inputCaptchaValue']"))).send_keys(captcha)
            submit_captcha = WebDriverWait(self.driver, timeout=3).until(EC.presence_of_element_located((By.XPATH, "//input[@value='Submit Captcha AND PROCEED']"))).click()
            self.logger.log(message='Captcha load Successfully.',
                            category='DEBUG')
            return True
        except Exception as e:
            self.logger.log(message='Error scraping captcha field.',
                            category='ERROR', exception=e)
            return False

    def backpage_setup(self):
        try:
            back_button = WebDriverWait(self.driver, timeout=8).until(
                EC.presence_of_element_located((By.XPATH, "//a[normalize-space()='BACK']"))
            ).click()
            # page_option.find_element(By.XPATH, "//option[@value='100']").click()
            self.logger.log(message="Successfully click back page button.",
                            category='INFO')
            try:
                captcha = WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "//font[@color='blue']")))
                if captcha:
                    self.logger.log(message="captcha page found.",
                            category='INFO')
                    self.captcha_solve()
            except:
                return
            time.sleep(3)
        except Exception as e:
            self.logger.log(message="Error on back page setup",
                            category='ERROR', exception=e)

    def select_page_count(self):
        try:
            page_option = WebDriverWait(self.driver, timeout=8).until(
                EC.presence_of_element_located((By.XPATH, "//select[@name='pagetable13_length']"))
            )
            page_option.click()
            WebDriverWait(page_option, timeout=8).until(
                EC.presence_of_element_located((By.XPATH, "//option[@value='100']"))
            ).click()
            # page_option.find_element(By.XPATH, "//option[@value='100']").click()
            self.logger.log(message="Update page par data limit to 100",
                            category='INFO')
            time.sleep(3)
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
            EC.presence_of_all_elements_located((By.XPATH, "//form[@name='rfqSearchForm']//table[@align='center']/tbody/tr[@class='columnClass' or @class='alternateColumnClass']"))
        )

        # Parsing through all rows in the current page
        while row_index < len(table_rows)-1:
            if golbal_break == True:
                self.logger.log(message='Fatched Data within the Published Date',
                            category='INFO')
                return
            try:
                table_rows = WebDriverWait(self.driver, timeout=10).until(
                    EC.presence_of_all_elements_located((By.XPATH, "//form[@name='rfqSearchForm']//table[@align='center']/tbody/tr[@class='columnClass' or @class='alternateColumnClass']"))
                )
                # Initializing tender object
                self.td = bigclass.Tenders(WEB_URL_NAME)
                self.td.data['published_date'] = fn.get_dwt()
                self.set_static_values()

                date_in_range = False
                time.sleep(1) # reduce scraping rate
                # Collecting fields that are available in table
                try:
                    self.td.data['tender_no'] = table_rows[row_index].find_element(By.XPATH, './td[2]/a').text.strip()
                    self.td.data['uid'] = self.td.data['tender_no']
                    self.logger.log(message='Successfully scraped tender_no field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping tender_no field.',
                                    category='ERROR', exception=e)
                    
                #move to details page
                details_page = self.tander_details_page(row=table_rows[row_index])
                    
                try:
                    self.td.data['authority_name'] = WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "//input[@id='organization.organizationName']"))).get_attribute("value")
                    self.logger.log(message='Successfully scraped authority_name field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping authority_name field.',
                                    category='ERROR', exception=e)
                
                date_in_range = self.parse_date()
                if date_in_range:
                    try:
                        self.td.data['tender_title'] = self.driver.find_element(By.XPATH,"//td[normalize-space()='Detailed Description']/following-sibling::td[1]").text
                        self.logger.log(message='Successfully scraped tender_title field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping tender_title field.',
                                        category='ERROR', exception=e)
                        
                    try:
                        self.td.data['description'] = self.td.data['tender_title']
                        self.logger.log(message='Successfully scraped description field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping description field.',
                                        category='ERROR', exception=e)
                        
                    try:
                        closing_date = self.driver.find_element(By.XPATH, "//td[normalize-space()='Bid Due Date']/following-sibling::td[1]").text
                        self.td.data['closing_date'] = fn.format_date(closing_date, EXISTING_DATE_FORMAT)
                        self.logger.log(message='Successfully scraped closing_date field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.td.data['closing_date'] = fn.date_after_n_months(6,fn.get_dwt())
                        self.logger.log(message='Error scraping closing_date field.',
                                        category='ERROR', exception=e)
                                            
                    # try:
                    #     self.td.data['estimated_cost'] = table_rows[row_index].find_element(By.XPATH, './td[8]').text.replace("₹","").replace(",","").strip()
                    #     self.logger.log(message='Successfully scraped estimated_cost field.',
                    #                     category='DEBUG')
                    # except Exception as e:
                    #     self.logger.log(message='Error scraping estimated_cost field.',
                    #                     category='ERROR', exception=e)
                    
                    
                    if details_page:
                        try:
                            address = self.driver.find_element(By.XPATH, "//td[normalize-space()='Division / District Name']/following-sibling::td[1]").text.strip()
                            self.td.data['address'] = address + ', Chhattisgarh, India'
                            self.logger.log(message='Successfully scraped address field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='Error scraping address field.',
                                            category='ERROR', exception=e)
                        
                        try:
                            contact_person = self.driver.find_element(By.XPATH, "//td[normalize-space()='Rfq Processor']/following-sibling::td[1]/a")
                            self.td.data['contact_person'] = contact_person.text.replace('-','').strip()
                            self.logger.log(message='Successfully scraped contact_person field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='Error scraping contact_person field.',
                                            category='ERROR', exception=e)
                        
                        try:
                            self.td.data['emd'] = self.driver.find_element(By.XPATH, "//td[normalize-space()='EMD/Bid Security']/following-sibling::td[1]").text.replace('INR','').strip()
                            self.logger.log(message='Successfully scraped emd field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.td.data['emd'] = "Refer Documents"
                            self.logger.log(message='Error scraping emd field, set to Refer Documents.',
                                            category='ERROR', exception=e)
                        
                        try:
                            contact_person.click()
                            self.goto_tab(1)
                            self.td.data['telephone'] = WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "//td[normalize-space()='Phone']/following-sibling::td[1]"))).text.strip()
                            if self.td.data['telephone'] == '-':
                                self.td.data['telephone'] = WebDriverWait(self.driver, timeout=1).until(EC.presence_of_element_located((By.XPATH, "//td[normalize-space()='Mobile']/following-sibling::td[1]"))).text.strip()
                            if self.td.data['telephone'] == "-":
                                self.td.data['telephone'] = None
                            self.logger.log(message='Successfully scraped telephone field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='telephone field not found.',
                                            category='WARNING')
                        
                        try:
                            self.td.data['email'] = self.driver.find_element(By.XPATH, "//td[normalize-space()='E-Mail']/following-sibling::td[1]").text.strip()
                            if self.td.data['email'] == "-":
                                self.td.data['email'] = None
                            self.logger.log(message='Successfully scraped email field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='email field not found.',
                                            category='WARNING')
                        
                        try:
                            self.td.data['fax_number'] = self.driver.find_element(By.XPATH, "//td[normalize-space()='Fax']/following-sibling::td[1]").text.strip()
                            if self.td.data['fax_number'] == "-":
                                self.td.data['fax_number'] = None
                            close_button = self.driver.find_element(By.XPATH, "//a[normalize-space()='Close']").click()
                            self.logger.log(message='Successfully scraped fax_number field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='fax_number field not found.',
                                            category='WARNING')
                            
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
      
                self.backpage_setup()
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
                EC.presence_of_element_located((By.XPATH, "//a[normalize-space()='NEXT']"))
            )
            self.driver.execute_script("arguments[0].click();", next_page_button)
            return True
        except:
            return False
        
    def parse_date(self,row=None):
        global date_matched_retry, golbal_break
        try:
            published_date = WebDriverWait(self.driver, timeout=3).until(
                    EC.presence_of_element_located((By.XPATH, "//td[normalize-space()='Bid Submission Start date']/following-sibling::td[1]"))
                ).text
            published_date = fn.format_date(published_date, EXISTING_DATE_FORMAT)
            if fn.is_date_within_threshold(published_date, START_DAYS_AGO, END_DAYS_AGO) != 0:
                self.logger.log(message=f"Published Date '{published_date}' is not within the given threshold, out of date matched count is: {date_matched_retry}")
                date_matched_retry -= 1
                if  date_matched_retry <= 0:
                    golbal_break = True

                return False

            self.td.data['original_published_date'] = published_date
            self.logger.log(message='Successfully scraped published_date field.',
                            category='DEBUG')
            return True
        except:
            self.logger.log(message='Could not scrape published_date field.',
                            category='WARNING')
            return False
            
    def tander_details_page(self,row=None,retries=2):
        try:
            tander_details_link = WebDriverWait(row, timeout=5).until(
                            EC.presence_of_element_located((By.XPATH, './td[2]/a'))
                        ).click()
            # ActionChains(self.driver).key_down(Keys.CONTROL).click(tander_details_link).key_up(Keys.CONTROL).perform()


            # self.goto_tab(-1)
            # try:
            #     WebDriverWait(self.driver, timeout=3).until(EC.presence_of_element_located((By.XPATH, "//span[@id='VTMSBodyContent_lblAddressValue']")))
            # except:
            #     self.goto_tab(1)
            #     WebDriverWait(self.driver, timeout=3).until(EC.presence_of_element_located((By.XPATH, "//span[@id='VTMSBodyContent_lblAddressValue']")))

            # self.logger.log(message=f'Successfully opened tander details page.',
            #                     category='DEBUG')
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
        self.td.data['estimated_cost'] = "Refer Documents"
        self.td.data['documents'] = URL

    def clean_data(self):
        # Cleaning data and additional formatting
        try:
            self.td.cleanup(filler='', translate_fields=['tender_title','description'])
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

    def date_after_n_days(self,n_months: int, date_str: str):
   
        # Get today's date
        today = datetime.now()
        
        # Calculate the previous date
        previous_date = today - timedelta(days=n_months)
        
        # Format the date as "DD/MM/YYYY"
        formatted_date = previous_date.strftime(date_str)
        
        return formatted_date


    

if __name__ == '__main__':
    try:
        Scraper()
    except Exception as e:
        logger.log(message="Error while running script.",
                   category='ERROR', exception=e)