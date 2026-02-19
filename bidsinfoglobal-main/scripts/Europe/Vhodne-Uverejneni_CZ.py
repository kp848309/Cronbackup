import time
import warnings
import logging
import re
import random
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from datetime import date, datetime, timedelta
from bidsinfoglobal import bigclass, functions as fn, output_json, logs, config


URL = "https://www.vhodne-uverejneni.cz/verejne-zakazky?filter%5B__persistent_token__%5D=67c5fa927db77&filter%5B__mw3_form__%5D=&m=xenorders&h=order&a=list&filter%5Blimit%5D=100&filter%5Bkeyword%5D=&filter%5Borganization_ico%5D=&filter%5Borganization_name%5D=&filter%5Bid_cpv_main_code%5D=%5B%5D&filter%5BuseExtendedFilter%5D=0"
WEB_URL_NAME = "Vhodne-Uverejneni_CZ"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = '%d.%m.%Y'
START_DAYS_AGO = 1
END_DAYS_AGO = 0
START_PAGE = 1




logger = logs.Logging(SCRIPT_NAME)


class Scraper:
    def __init__(self, url,web_url_name,script_name,existing_date_format,start_days_ago,end_days_ago,start_page):
        self.url = url
        self.web_url_name = web_url_name
        self.script_name = script_name
        self.existing_date_format = existing_date_format
        self.start_days_ago = start_days_ago
        self.end_days_ago = end_days_ago
        self.start_page = start_page
        self.total_scraped = 0
        self.pages_parsed = 0
        self.logger = logger
        self.scrape_complete = False
        self.scrape_retries = 1
        self.date_matched_retry = 100000 # if not any threshold match after 'self.date_matched_retry' script auto end
        self.golbal_break = False
        
        # Ignoring all warnings from modules
        warnings.filterwarnings("ignore", category=FutureWarning)

        # Suppress all logs below ERROR level
        logging.basicConfig(level=logging.ERROR)

        self.logger.log(f"Starting data fetching between dates {self.date_after_n_days(self.start_days_ago,'%d/%m/%Y')} to {self.date_after_n_days(self.end_days_ago,'%d/%m/%Y')}.",
                        category='INFO')
        self.json_saver = output_json.DataSaver(self.script_name, fields=config.TD_FIELDS)

        self.main()

        # Save any unsaved data to json
        self.json_saver.save_to_json()
        self.logger.log(f"All data stored as JSON. SCRAPED {self.total_scraped} documents.",
                        category='INFO')
        
    #done
    def main(self, start_page=START_PAGE):
     
        try:
            # Setting up the chromedriver
            try:
                self.driver = fn.init_chrome_driver(options_list=['--headless', '--disable-gpu',
            '--no-sandbox','--disable-dev-shm-usage'])#'--headless','--ignore-certificate-errors','--allow-running-insecure-content','--disable-web-security','--log-level=3','--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36' ## when script final make it headless
                self.driver.maximize_window()
                self.logger.log(message=f"Initialized chromedriver.",
                                category='INFO')
            except Exception as e:
                self.scrape_retries -= 1
                self.logger.log(message="Chromedriver could not be initialized. TERMINATING SCRIPT.",
                                category='CRITICAL', exception=e)

            # Loading website
            try:
                if self.golbal_break == True:
                    self.logger.log(message='Fatched Data within the Published Date',
                                category='INFO')
                    self.driver.quit()
                    return
                fn.load_page(self.driver, url=self.url)
                self.logger.log(message=f"Webpage loaded successfully.",
                                category='INFO')
            except Exception as e:
                self.scrape_retries -= 1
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
            self.scrape_retries -= 1

        self.driver.quit()

        if not self.scrape_complete and self.scrape_retries >= 0:
            self.main(self.pages_parsed + 1)
  
    #done
    def search_setup(self):
        try:
            
            #common button
            try:
                element = WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.XPATH, "//button[@id='using_cookies_confirm_button']")))
                self.driver.execute_script("arguments[0].click();", element)
                self.logger.log("Accept cookies.", category='INFO')   
                time.sleep(2)
            except:
                self.logger.log("Accept cookies button not found.", category='INFO')   
            self.logger.log(message=f"search setup done successfully.",
                                category='INFO')

        except Exception as e:
            self.logger.log(message="Advance search faild",
                            category='ERROR', exception=e)

   
    #done
    def parse_table(self):
        MAX_RETRIES = 2
        row_index = 0
        retries = MAX_RETRIES
        time.sleep(3)
        table_rows = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_all_elements_located((By.XPATH, "//table[@class='order_list_table']/tbody/tr"))
        )

        # Parsing through all rows in the current page
        while row_index < len(table_rows):
            if self.golbal_break == True:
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
                
                self.td.data['documents'] = url =WebDriverWait(table_rows[row_index], timeout=10).until(EC.presence_of_element_located((By.XPATH, "./td[1]/a[1]"))).get_attribute('href')
                details_page = self.tander_details_page(url=url)
                date_in_range = self.parse_date()
                if date_in_range:
                    try:
                        self.td.data['authority_name'] = WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "//th[normalize-space()='Název']/following-sibling::td[1]"))).text.strip()
                        self.logger.log(message='Successfully scraped authority_name field.',category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping authority_name field.',category='ERROR', exception=e)
                        
                    try:
                        address1 = self.driver.find_element(By.XPATH, "//th[normalize-space()='Hlavní místo plnění']/following-sibling::td[1]").text.strip()
                        address2 = self.driver.find_element(By.XPATH, "//th[normalize-space()='Adresa']/following-sibling::td[1]").text.strip().replace('\n', ',')
                        self.td.data['address'] = address1 +f', {address2}'+ ', CZECH REPUBLIC'  # if add anything add here + str
                        self.logger.log(message='Successfully scraped address field.',category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping address field.',category='ERROR', exception=e)
                        
                    try:
                        self.td.data['tender_title'] = self.driver.find_element(By.XPATH, "//th[normalize-space()='Název zakázky']/following-sibling::td[1]").text.strip()
                        self.logger.log(message='Successfully scraped tender_title field.',category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping tender_title field.',category='ERROR', exception=e)                    
                        
                    try:
                        self.td.data['description'] = self.driver.find_element(By.XPATH, "//th[normalize-space()='Popis']/following-sibling::td[1]").text.strip()
                        self.logger.log(message='Successfully scraped description field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping description field.',
                                        category='ERROR', exception=e)                    

                    try:
                        self.td.data['tender_no'] =  self.driver.find_element(By.XPATH, "//th[normalize-space()='Systémové číslo']/following-sibling::td[1]").text.strip()
                        self.logger.log(message='Successfully scraped tender_no field.',category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping tender_no field.',category='ERROR', exception=e)      
                        
                    try:
                        closing_date = self.driver.find_element(By.XPATH, "//th[normalize-space()='Datum ukončení příjmu nabídek']/following-sibling::td[1]").text.strip().split(' ')[0].strip()
                        self.td.data['closing_date'] = fn.format_date(closing_date, self.existing_date_format)
                        self.logger.log(message='Successfully scraped closing_date field.',category='DEBUG')
                    except Exception as e:
                        self.td.data['closing_date'] = fn.date_after_n_months(6,fn.get_dwt()) #Use only if mentioned in the document
                        self.logger.log(message='closing_date field not found set it to after 6 month date.',category='WARNING')             
                              

                    
                    try:
                        self.td.data['estimated_cost'] = self.driver.find_element(By.XPATH, "//th[normalize-space()='Předpokládaná hodnota v Kč bez DPH']/following-sibling::td[1]").text.strip().replace(',','').replace(' ','')
                        if self.td.data['estimated_cost']  == 'Kč' or self.td.data['estimated_cost']  == '0 Kč' or self.td.data['estimated_cost']  == '0Kč' or self.td.data['estimated_cost']  == '':
                            self.td.data['estimated_cost']  == 'Refer Documents'

                        self.logger.log(message='Successfully scraped emestimated_cost field.',category='DEBUG')
                    except Exception as e:
                        self.td.data['estimated_cost']  == 'Refer Documents'
                        self.logger.log(message='Error scraping estimated_cost field.',category='ERROR', exception=e)
  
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
            self.scrape_retries = 1
        else:
            self.scrape_complete = True

    #done   
    def parse_date(self,row=None):
        try:
            published_date = WebDriverWait(self.driver, timeout=15).until(
                    EC.presence_of_element_located((By.XPATH, "//th[normalize-space()='Datum uveřejnění']/following-sibling::td[1]"))
                ).text.strip()
            published_date = fn.format_date(published_date, self.existing_date_format)
            in_range = fn.is_date_within_threshold(published_date, self.start_days_ago, self.end_days_ago)
            if in_range == -1 and self.date_matched_retry > 100:
                self.date_matched_retry = 100
                self.date_matched_retry -= 1
                if  self.date_matched_retry <= 0:
                    self.golbal_break = True
                self.logger.log(message=f"Published Date '{published_date}' is not within the given threshold, out of date matched count is: {self.date_matched_retry}")
                return False
            elif in_range != 0:
                self.logger.log(message=f"Published Date '{published_date}' is not within the given threshold")#, out of date matched count is: {self.date_matched_retry}")
                self.date_matched_retry -= 1
                if  self.date_matched_retry <= 0:
                    self.golbal_break = True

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
    def tander_details_page(self,xpath=None,row=None,url=None,retries=2):
        try:
            if url:
                # Open the link in a new tab using JavaScript when href link found
                self.driver.execute_script(f"window.open('{url}', '_blank');")
            else:
                element = WebDriverWait(row, 10).until(EC.presence_of_element_located((By.XPATH, xpath)))
                self.driver.execute_script("arguments[0].click();", element)
                self.logger.log("Navigating to details page.", category='INFO')   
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
                self.tander_details_page(self,row=row,url=url,retries=retries)

    #done
    def set_static_values(self):
        # Filling in static fields
        self.td.data['tender_type'] = "Live"
        self.td.data['tender_competition'] = "Not-Specified"
        self.td.data['country'] = "Czech Republic"
        self.td.data['regions'] = "Central Europe, Europe"
        self.td.data['funding_agency'] = "Self-Funded"

    #done
    def clean_data(self):
        # Cleaning data and additional formatting
        try:
            self.td.cleanup(filler='', translate_fields=['tender_title','description','authority_name','address']) #'tender_title','description'
            for key, value in self.td.data.items():
                if value == None and key != 'cpv_codes' and key != 'big_ref_no' and key != 'sectors':
                    self.td.data[key] = 'Refer Documents'
            self.logger.log(message=f'Successfully cleaned and formatted document fields.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message=f'Error cleaning up the document fields.',
                            category='ERROR', exception=e)

    #done
    def goto_tab(self, n):
        self.driver.switch_to.window(self.driver.window_handles[n])

    #done
    def clear_extra_tabs(self):
        for tab in self.driver.window_handles[1:]:
            self.driver.switch_to.window(tab)
            self.driver.close()
        self.driver.switch_to.window(self.driver.window_handles[0])

    #done    
    def goto_next_page(self):
        try:
            element = WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.XPATH, "(//div[@class='arrow-num active'])[1]/following-sibling::a[1]")))
            self.driver.execute_script("arguments[0].click();", element)
            self.logger.log(f'Successfully move to page. {self.start_page}', category='INFO')
            self.start_page +=1
            return True
        except Exception as e:
            self.logger.log(message=f'No next page found last page is : {self.start_page}',
                                        category='WARNING')
            return False
      

    #done
    def date_after_n_days(self, days, format_str="%d/%m/%Y"):
        return (datetime.now() - timedelta(days=days)).strftime(format_str)
        

if __name__ == '__main__':
    try:
        Scraper(url=URL,web_url_name=WEB_URL_NAME,script_name="TD_" + WEB_URL_NAME,existing_date_format=EXISTING_DATE_FORMAT
                ,start_days_ago=START_DAYS_AGO,end_days_ago=END_DAYS_AGO,start_page=START_PAGE)
    except Exception as e:
        logger.log(message="Error while running script.",
                   category='ERROR', exception=e)