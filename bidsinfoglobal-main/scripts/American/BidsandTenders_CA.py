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
from selenium.webdriver.support.ui import Select

URL = "https://www.bidsandtenders.com/bid-opportunities/"
WEB_URL_NAME = "BidsandTenders_CA"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = "%b %d, %Y %I:%M %p"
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
                self.driver = fn.init_chrome_driver(options_list=['--headless','--ignore-certificate-errors'])#'--headless','--ignore-certificate-errors','--allow-running-insecure-content','--disable-web-security','--log-level=3' ## when script final make it headless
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
            try:
                accept_cookies = WebDriverWait(self.driver, timeout=10).until(
                    EC.presence_of_element_located((By.XPATH, "//a[@id='hs-eu-confirmation-button']"))
                ).click()
                self.logger.log(message="click on kind accept_cookies popup box",category="INFO")
            except:
                pass
            iframe = self.driver.find_element(By.XPATH, "//iframe[contains(@name,'Bid Opportunities')]")
            self.driver.switch_to.frame(iframe)

            time.sleep(2)
            
            try:
                accept_cookies = WebDriverWait(self.driver, timeout=10).until(
                    EC.presence_of_element_located((By.XPATH, "//a[@id='hs-eu-confirmation-button']"))
                ).click()
                # self.driver.execute_script("window.scrollTo(0, 1500);")
                self.logger.log(message="click on kind accept_cookies popup box",category="INFO")
            except:
                pass
            time.sleep(2)

            date_range_fileter = WebDriverWait(self.driver, timeout=10).until(
                    EC.presence_of_element_located((By.XPATH, "//th[@id='UtcPublishDate']"))
                )
            print('date_range_fileter:',date_range_fileter)
            self.driver.execute_script("arguments[0].scrollIntoView(true);", date_range_fileter)
            date_range_fileter.click()
            time.sleep(4)
            date_range_fileter = WebDriverWait(self.driver, timeout=10).until(
                    EC.presence_of_element_located((By.XPATH, "//th[@id='UtcPublishDate']"))
                ).click()
            time.sleep(4)
            
        except Exception as e:
            self.logger.log(message="Advance search faild",
                            category='ERROR', exception=e)
        #page_count_setup
        self.select_page_count()


    def select_page_count(self):
        '''impliment this on serch setup'''
        try:
            # Switch to the iframe that contains the desired element
            
            page_option = WebDriverWait(self.driver, timeout=8).until(
                EC.presence_of_element_located((By.XPATH, "//select[@id='selectPageSize']"))
            )
            page_option.click()
            WebDriverWait(page_option, timeout=8).until(
                EC.presence_of_element_located((By.XPATH, "./option[@value = '200']"))
            ).click()
            self.logger.log(message="Update page par data limit to 200",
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
        try:
            iframe = self.driver.find_element(By.XPATH, "//iframe[contains(@name,'Bid Opportunities')]")
            self.driver.switch_to.frame(iframe)
        except:
            pass

        table_rows = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_all_elements_located((By.XPATH, "//table[@id='bidsTable']/tbody/tr"))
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

                try:
                    iframe = self.driver.find_element(By.XPATH, "//iframe[contains(@name,'Bid Opportunities')]")
                    self.driver.switch_to.frame(iframe)
                except:
                    pass

                date_in_range = False
                # time.sleep(1) # reduce scraping rate
                # Collecting fields that are available in table and #move to details page

                # incase data in first page table use table_rows[row_index] instend of self.driver

                

                '''change the below code to based on main page and the details page data available'''
                # time.sleep(2)

                date_in_range = self.parse_date(row=table_rows[row_index])
                if date_in_range:
                    try:
                        self.td.data['authority_name'] = WebDriverWait(table_rows[row_index], timeout=10).until(EC.presence_of_element_located((By.XPATH, "./td[5]"))).text.strip()
                        self.logger.log(message='Successfully scraped authority_name field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping authority_name field.',
                                        category='ERROR', exception=e)


                    try:
                        self.td.data['tender_title'] = table_rows[row_index].find_element(By.XPATH, "./td[1]").text.strip()
                        self.logger.log(message='Successfully scraped tender_title field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping tender_title field.',
                                        category='ERROR', exception=e)  
                    try:
                        closing_date = table_rows[row_index].find_element(By.XPATH, "./td[4]").text.strip()[:-3].strip()
                        self.td.data['closing_date'] = fn.format_date(closing_date, EXISTING_DATE_FORMAT)
                        self.logger.log(message='Successfully scraped closing_date field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.td.data['closing_date'] = fn.date_after_n_months(6,fn.get_dwt()) #Use only if mentioned in the document
                        self.logger.log(message='Error scraping closing_date field.',
                                    category='ERROR', exception=e) 
                        

                                      
                    url = self.td.data['documents'] = WebDriverWait(table_rows[row_index], timeout=10).until(EC.presence_of_element_located((By.XPATH, "./td[6]/a"))).get_attribute('href')
             
                    details_page = self.tander_details_page(url=url)
                    
                                            
                    try:
                        # self.td.data['description'] = self.driver.find_element(By.XPATH, "//th[contains(normalize-space(),'Description:')]/following-sibling::td").text.strip()
                        self.td.data['description'] = WebDriverWait(self.driver, timeout=3).until(EC.presence_of_element_located((By.XPATH, "//th[contains(normalize-space(),'Description:')]/following-sibling::td"))).text.strip()
                        self.logger.log(message='Successfully scraped description field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping description field.',
                                        category='ERROR', exception=e)  
                                           
                    try:
                        all_email = ''
                        emails = self.driver.find_elements(By.XPATH, "//div[@class='x-grid3-cell-inner x-grid3-col-Email']/a")
                        if emails:
                            for email in emails:
                                email_text = email.text.strip()
                                all_email += email_text + ', '
                            self.td.data['email'] = all_email                        
                            self.logger.log(message='Successfully scraped email field.',
                                            category='DEBUG')
                        else:
                            self.td.data['email'] = 'Refer Documents'
                            self.logger.log(message='email field not found and set it to Refer Documents.',
                                            category='WARNING')
                        print('emails: ',all_email)
                    except Exception as e:
                        self.td.data['email'] = 'Refer Documents'
                        self.logger.log(message='email field not found and set it to Refer Documents.',
                                        category='WARNING')

                    try:
                        all_names= ''
                        c_names= self.driver.find_elements(By.XPATH, "//div[@class='x-grid3-cell-inner x-grid3-col-FullName']")
                        if c_names:
                            for name in c_names:
                                name_text = name.text.strip()
                                all_names += name_text + ', '
                            self.td.data['contact_person'] = all_names
                            self.logger.log(message='Successfully scraped contact_person field.',
                                        category='DEBUG')
                            
                        else:
                            self.td.data['contact_person'] = 'Refer Documents'
                            self.logger.log(message='emcontact_person field not found and set it to Refer Documents.',
                                            category='WARNING')
                        print('all_names: ',all_names)
                    except Exception as e:
                        self.logger.log(message='Error scraping contact_person field.',
                                        category='ERROR', exception=e)                        

                    
                  
                  

                    try:
                        self.td.data['tender_no'] =  self.driver.find_element(By.XPATH, "//th[contains(normalize-space(),'Bid Number:')]/following-sibling::td").text.strip()
                        self.logger.log(message='Successfully scraped tender_no field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping tender_no field.',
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
            try:
                iframe = self.driver.find_element(By.XPATH, "//iframe[contains(@name,'Bid Opportunities')]")
                self.driver.switch_to.frame(iframe)
            except:
                pass

            total_docs = self.driver.find_element(By.ID, "display-total-count").text.strip()
            to_docs_num = self.driver.find_element(By.ID, "display-to-number").text.strip()
            print('total_docs: ',int(total_docs),'to_docs_num: ',int(to_docs_num))
            if int(to_docs_num) == int(total_docs):
                return False
            next_page_button = WebDriverWait(self.driver, timeout=5).until(
                EC.presence_of_element_located((By.XPATH, "//a[@aria-label='Next']"))
            )
            self.driver.execute_script("arguments[0].click();", next_page_button)
            return True
        except:
            return False
        
    def parse_date(self,row=None):
        global date_matched_retry, golbal_break
        try:
            published_date = WebDriverWait(row, timeout=5).until(
                    EC.presence_of_element_located((By.XPATH, "./td[3]"))
                ).text.strip()[:-3].strip()
            print('published_date: ',published_date)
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
        self.td.data['emd'] = "Refer Documents"
        self.td.data['estimated_cost'] = "Refer Documents"
        self.td.data['address'] = "Canada"
        self.td.data['country'] = "Canada"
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
                self.driver = fn.init_chrome_driver(options_list=['--headless','--ignore-certificate-errors'])#'--headless','--ignore-certificate-errors','--allow-running-insecure-content','--disable-web-security','--log-level=3' ## when script final make it headless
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
            try:
                accept_cookies = WebDriverWait(self.driver, timeout=10).until(
                    EC.presence_of_element_located((By.XPATH, "//a[@id='hs-eu-confirmation-button']"))
                ).click()
                self.logger.log(message="click on kind accept_cookies popup box",category="INFO")
            except:
                pass
            iframe = self.driver.find_element(By.XPATH, "//iframe[contains(@name,'Bid Opportunities')]")
            self.driver.switch_to.frame(iframe)

            time.sleep(2)
            
            try:
                accept_cookies = WebDriverWait(self.driver, timeout=10).until(
                    EC.presence_of_element_located((By.XPATH, "//a[@id='hs-eu-confirmation-button']"))
                ).click()
                # self.driver.execute_script("window.scrollTo(0, 1500);")
                self.logger.log(message="click on kind accept_cookies popup box",category="INFO")
            except:
                pass

            time.sleep(2)
            dropdown = WebDriverWait(self.driver, timeout=10).until(
                    EC.presence_of_element_located((By.XPATH, "//*[@id='selectStatus']"))  #//select[@id='selectStatus']
                )
            select = Select(dropdown)

            # Select the option with visible text "Awarded"
            select.select_by_visible_text("Awarded")
            time.sleep(2)
            self.driver.find_element(By.XPATH, "//button[@id='searchButton']").click()

            date_range_fileter = WebDriverWait(self.driver, timeout=10).until(
                    EC.presence_of_element_located((By.XPATH, "//th[@id='UtcPublishDate']"))
                )
            self.driver.execute_script("arguments[0].scrollIntoView(true);", date_range_fileter)
            date_range_fileter.click()
            time.sleep(4)
            date_range_fileter = WebDriverWait(self.driver, timeout=10).until(
                    EC.presence_of_element_located((By.XPATH, "//th[@id='UtcPublishDate']"))
                ).click()
            time.sleep(4)
            
        except Exception as e:
            self.logger.log(message="Advance search faild",
                            category='ERROR', exception=e)
        #page_count_setup
        self.select_page_count()

    def select_page_count(self):
        '''impliment this on serch setup'''
        try:
            # Switch to the iframe that contains the desired element
            
            page_option = WebDriverWait(self.driver, timeout=8).until(
                EC.presence_of_element_located((By.XPATH, "//select[@id='selectPageSize']"))
            )
            page_option.click()
            WebDriverWait(page_option, timeout=8).until(
                EC.presence_of_element_located((By.XPATH, "./option[@value = '200']"))
            ).click()
            self.logger.log(message="Update page par data limit to 200",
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
        try:
            iframe = self.driver.find_element(By.XPATH, "//iframe[contains(@name,'Bid Opportunities')]")
            self.driver.switch_to.frame(iframe)
        except:
            pass
        table_rows = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_all_elements_located((By.XPATH, '//*[@id="bidsTable"]/tbody/tr'))
        )

        # Parsing through all rows in the current page
        while row_index < len(table_rows):
            try:
                iframe = self.driver.find_element(By.XPATH, "//iframe[contains(@name,'Bid Opportunities')]")
                self.driver.switch_to.frame(iframe)
            except:
                pass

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
                date_in_range = self.parse_date(row=table_rows[row_index])
                if date_in_range:
                    # incase data in first page table use table_rows[row_index] instend of self.driver
                    try:
                        self.ca.data['org_name'] = WebDriverWait(table_rows[row_index], timeout=10).until(EC.presence_of_element_located((By.XPATH, "./td[5]"))).text.strip()
                        self.logger.log(message='Successfully scraped org_name field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping org_name field.',
                                        category='ERROR', exception=e)
                                            
                    try:
                        self.ca.data['title'] = table_rows[row_index].find_element(By.XPATH, "./td[1]").text.strip()
                        self.logger.log(message='Successfully scraped title field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping title field.',
                                        category='ERROR', exception=e)         
       

                    url = self.ca.data['documents'] = WebDriverWait(table_rows[row_index], timeout=10).until(EC.presence_of_element_located((By.XPATH, "./td[6]/a"))).get_attribute('href')
                    details_page = self.tander_details_page(url=url)

                    '''change the below code to based on main page and the details page data available'''
                    # time.sleep(2)

                             
                    try:
                        try:
                            self.ca.data['contractor_details'] = self.driver.find_element(By.XPATH,"//h2[normalize-space()='Awarded Summary']/following-sibling::p[1]").text.replace('awarded to:','').replace('AWARDED TO:','').strip()
                        except:
                            self.ca.data['contractor_details'] = self.driver.find_element(By.XPATH,"//div[@id='ext-gen81']//table[@class='x-grid3-row-table']/tbody/tr/td[1]").text.strip()
                        self.logger.log(message='Successfully scraped contractor_details field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.ca.data['contractor_details'] = 'Refer Documents'
                        self.logger.log(message='no found contractor_details field set as Refer Documents.',
                                        category='WARNING')
                        
                    try:
                        self.ca.data['tender_notice_no'] =  self.ca.data['uid'] = self.driver.find_element(By.XPATH,"//th[contains(.,'Bid Number:')]/following-sibling::td").text.strip()
                        self.logger.log(message='Successfully scraped tender_notice_no field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping tender_notice_no field.',
                                        category='ERROR', exception=e)
                        
                    try:
                        final_description = ''
                        descriptions = self.driver.find_elements(By.XPATH,"//th[contains(.,'Description:')]/following-sibling::td/p")
                        if descriptions:
                            for description in descriptions:
                                final_description += description.text.strip() + ' '
                        self.ca.data['description'] = final_description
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
            try:
                iframe = self.driver.find_element(By.XPATH, "//iframe[contains(@name,'Bid Opportunities')]")
                self.driver.switch_to.frame(iframe)
            except:
                pass
            
            total_docs = self.driver.find_element(By.ID, "display-total-count").text.strip()
            to_docs_num = self.driver.find_element(By.ID, "display-to-number").text.strip()
            print('total_docs: ',int(total_docs),'to_docs_num: ',int(to_docs_num))
            if int(to_docs_num) == int(total_docs):
                return False
            next_page_button = WebDriverWait(self.driver, timeout=5).until(
                EC.presence_of_element_located((By.XPATH, "//a[@aria-label='Next']"))
            )
            self.driver.execute_script("arguments[0].click();", next_page_button)
            return True
        except:
            return False
     
    def parse_date(self,row=None):
        global date_matched_retry, golbal_break
        try:
            published_date = WebDriverWait(row, timeout=5).until(
                    EC.presence_of_element_located((By.XPATH, "./td[3]"))
                ).text.strip()[:-3].strip()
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
            # Open the link in a new tab using JavaScript when href link found
            self.clear_extra_tabs()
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
        # self.ca.data['tender_type'] = "Live" ex
        self.ca.data['org_address'] = "Canada" 
        self.ca.data['project_location'] = 'Canada'  
        self.ca.data['regions'] = 'Northern America, America'  
        self.ca.data['funding_agency'] = 'Self-Funded'  
        pass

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


if __name__ == '__main__':
    try:
        Scraper()
        SCRIPT_NAME = "CA_" + WEB_URL_NAME
        CA_Scraper()
    except Exception as e:
        logger.log(message="Error while running script.",
                   category='ERROR', exception=e)