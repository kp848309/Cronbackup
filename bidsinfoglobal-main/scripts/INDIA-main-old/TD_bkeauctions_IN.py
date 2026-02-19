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


URL = "https://www.bankeauctions.com/"
WEB_URL_NAME = "bkeauctions_IN"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = "%d %b %Y %H:%M"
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
            time.sleep(1)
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

            kind_attention_button = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//button[@id='cboxClose']"))
            ).click()
            self.logger.log(message="click on kind attention popup box",category="INFO")

        except Exception as e:
            self.logger.log(message="Advance search faild",
                            category='ERROR', exception=e)
        #page_count_setup
        # self.select_page_count()

        
    def parse_table(self):
        global scrape_retries, scrape_complete,golbal_break
        MAX_RETRIES = 2
        row_index = 0
        retries = MAX_RETRIES
        time.sleep(3)
        filter_div = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_element_located((By.XPATH, "//div[@id='big_table_filter']"))
        )
        table_rows =self.driver.find_elements(By.XPATH, "//table[@id='big_table']/tbody/tr")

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
                try:
                    self.td.data['authority_name'] = WebDriverWait(table_rows[row_index], timeout=10).until(EC.presence_of_element_located((By.XPATH, "./td[3]"))).text.strip()
                    self.logger.log(message='Successfully scraped authority_name field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping authority_name field.',
                                    category='ERROR', exception=e)

                try:
                    address = table_rows[row_index].find_element(By.XPATH, "./td[5]").text.strip()
                    self.td.data['address'] = address + ', India' # if add anything add here + str
                    self.logger.log(message='Successfully scraped address field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping address field.',
                                    category='ERROR', exception=e)
                    
                try:
                    self.td.data['tender_title'] = table_rows[row_index].find_element(By.XPATH, "./td[4]").text.replace("I am interested","").strip()
                    self.logger.log(message='Successfully scraped tender_title field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping tender_title field.',
                                    category='ERROR', exception=e)    
                    
                try:
                    closing_date = table_rows[row_index].find_element(By.XPATH, "./td[6]").text.strip() +  ' 00:00'
                    self.td.data['closing_date'] = fn.format_date(closing_date, EXISTING_DATE_FORMAT)
                    self.logger.log(message='Successfully scraped closing_date field.',
                                    category='DEBUG')
                except Exception as e:
                    self.td.data['closing_date'] = fn.date_after_n_months(6,fn.get_dwt()) #Use only if mentioned in the document
                    self.logger.log(message='Error scraping closing_date field.',
                                category='ERROR', exception=e) 

                try:
                    self.td.data['estimated_cost'] = table_rows[row_index].find_element(By.XPATH, "./td[7]").text.replace(',','').strip()
                    self.logger.log(message='Successfully scraped estimated_cost field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping estimated_cost field.',
                                    category='ERROR', exception=e)
                     

                try:
                    self.td.data['emd'] = table_rows[row_index].find_element(By.XPATH, "./td[8]").text.replace(',','').strip()
                    self.logger.log(message='Successfully scraped emd field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping emd field.',
                                    category='ERROR', exception=e)     
                        
                # incase data in first page table use table_rows[row_index] instend of self.driver
                hidan_id = table_rows[row_index].find_element(By.XPATH, "./td[11]").get_attribute("innerHTML")  #.get_attribute("innerHTML") For hiden html

                details_page = self.tander_details_page(url=URL+hidan_id)

                '''change the below code to based on main page and the details page data available'''
                # time.sleep(2)

                date_in_range = self.parse_date()
                if date_in_range:
                    try:
                        self.td.data['description'] = self.driver.find_element(By.XPATH, "//div[contains(text(), 'Property Description')]/following-sibling::div").text.strip()
                        self.logger.log(message='Successfully scraped description field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping description field.',
                                        category='ERROR', exception=e)                    

                    try:
                        self.td.data['tender_no'] =  self.driver.find_element(By.XPATH, "//div[contains(text(), 'Event No.')]/following-sibling::div").text.strip()
                        self.logger.log(message='Successfully scraped tender_no field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping tender_no field.',
                                        category='ERROR', exception=e)                                                                                               
                                                                
                    try:
                        self.td.data['documents'] = URL+hidan_id
                        self.logger.log(message='Successfully scraped documents field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping documents field.',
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

                # try:
                #     scrol_down = self.driver.execute_script("window.scrollBy(0, 55);")
                #     self.logger.log(message=f'Page Scroll Down to 55px',
                #             category='INFO')
                #     time.sleep(1)
                # except:self.driver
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
                EC.presence_of_element_located((By.XPATH, "//a[@class='next paginate_button']"))
            )
            self.driver.execute_script("arguments[0].click();", next_page_button)
            return True
        except:
            return False
        
    def parse_date(self,row=None):
        global date_matched_retry, golbal_break
        try:
            published_date = WebDriverWait(self.driver, timeout=5).until(
                    EC.presence_of_element_located((By.XPATH, "//div[contains(text(), 'Press Release Date :')]/following-sibling::div"))
                ).text.strip()
            published_date = fn.format_date(published_date, EXISTING_DATE_FORMAT)
            in_range = fn.is_date_within_threshold(published_date, START_DAYS_AGO, END_DAYS_AGO)
            if in_range == -1 and date_matched_retry > 200:
                date_matched_retry = 200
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
        self.td.data['tender_competition'] = "Domestic Competitive Bidding"
        self.td.data['country'] = "India"
        self.td.data['regions'] = "South Asia, SAARC, Asia, Asia Pacific"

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
    except Exception as e:
        logger.log(message="Error while running script.",
                   category='ERROR', exception=e)