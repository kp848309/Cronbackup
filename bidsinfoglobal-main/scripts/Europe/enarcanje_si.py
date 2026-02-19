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


URL = "https://www.enarocanje.si/#/pregled-objav"
WEB_URL_NAME = "enarcanje_si"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = "%d.%m.%Y"
CLOSING_DATE_FORMAT = "%d.%m.%Y %H:%M"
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

        self.logger.log(f"Starting data fetching between dates {self.date_after_n_days(START_DAYS_AGO,'%d.%m.%Y')} to {self.date_after_n_days(END_DAYS_AGO,'%d.%m.%Y')}.",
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
            click_on_select_box = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//div[@class='relative bg']"))
            ).click()
            self.logger.log(message="click on select.",category="INFO")

            select_planning = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//li[normalize-space()='Načrtovanje']"))
            ).click()
            self.logger.log(message="click on planning.",category="INFO")

            click_on_select_box = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//div[@class='relative bg']"))
            ).click()
            self.logger.log(message="click on select.",category="INFO")


            select_order = WebDriverWait(self.driver, timeout=20).until(
                EC.presence_of_element_located((By.XPATH, "//li[normalize-space()='Naročilo']"))
            ).click()
            self.logger.log(message="click on the order.",category="INFO")


            apply_button = WebDriverWait(self.driver, timeout=3).until(
                EC.presence_of_element_located((By.XPATH, "//button[normalize-space()='Išči']"))
            ).click()
            self.logger.log(message="click on search button.",category="INFO")
            time.sleep(4)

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
            EC.presence_of_all_elements_located((By.XPATH, "//table[@class='table table-hover bg-white']/tbody/tr"))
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

                

                '''change the below code to based on main page and the details page data available'''
                # time.sleep(2)

                date_in_range = self.parse_date(row=table_rows[row_index])
                if date_in_range:
                    try:
                        self.td.data['authority_name'] = table_rows[row_index].find_element(By.XPATH, "./td[1]/span").text.strip()
                        self.logger.log(message='Successfully scraped authority_name field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping authority_name field.',
                                        category='ERROR', exception=e)
                        
                    try:
                        self.td.data['tender_title'] = table_rows[row_index].find_element(By.XPATH, "./td[2]/span").text.strip()
                        self.logger.log(message='Successfully scraped tender_title field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping tender_title field.',
                                        category='ERROR', exception=e)

                    try:
                        self.td.data['tender_no'] =  table_rows[row_index].find_element(By.XPATH, "./td[4]/span").text.strip()
                        self.logger.log(message='Successfully scraped tender_no field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping tender_no field.',
                                        category='ERROR', exception=e)   

                    try:
                        self.td.data['uid'] =  table_rows[row_index].find_element(By.XPATH, "./td[4]/span").text.strip()
                        self.logger.log(message='Successfully scraped uid field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping uid field.',
                                        category='ERROR', exception=e)

                    details_page = self.tander_details_page(row=table_rows[row_index])

                    if details_page:                           
                        try:
                            
                            self.td.data['telephone'] = WebDriverWait(self.driver, timeout=15).until(
                                EC.presence_of_element_located((By.XPATH, "(//span[contains(text(), 'Tel.:')]/span)[1]"))
                            ).text.strip()
                            self.logger.log(message='Successfully scraped telephone field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='Error scraping telephone field.',
                                            category='ERROR', exception=e)   
                                            
                        try:
                            email = self.driver.find_element(By.XPATH, "(//span[contains(text(), 'E-naslov:')]/span)[1]").text.strip()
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
                            self.td.data['country'] = self.driver.find_element(By.XPATH, "(//span[contains(text(), 'Država:')]/span)[1]").text.strip()
                            self.logger.log(message='Successfully scraped country field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='Error scraping country field.',
                                            category='ERROR', exception=e)    

                        try:
                            self.driver.execute_script("window.scrollBy(0, 500);")
                            postal_address =  WebDriverWait(self.driver, timeout=15).until(
                                EC.presence_of_element_located((By.XPATH, "(//span[contains(text(), 'Poštni naslov:')]/span)[1]"))
                            ).text.strip()
                            city =  WebDriverWait(self.driver, timeout=15).until(
                                EC.presence_of_element_located((By.XPATH, "(//span[contains(text(), 'Mesto: ')]/span)[1]"))
                            ).text.strip()
                            postal_code =  WebDriverWait(self.driver, timeout=15).until(
                                EC.presence_of_element_located((By.XPATH, "(//span[contains(text(), 'Poštna številka:')]/span)[1]"))
                            ).text.strip()
                            self.td.data['address'] = f"{postal_address}, {city}, {postal_code}, {self.td.data['country']}"  # if add anything add here + str
                            self.logger.log(message='Successfully scraped address field.',
                                            category='DEBUG')
                            
                        except Exception as e:
                            self.logger.log(message='Error scraping address field.',
                                            category='ERROR', exception=e)
                            
                            
                        try:
                            try:
                                description = self.driver.find_element(By.XPATH, "(//span[contains(text(), 'Kratek opis:')]/span)[1]").text.strip()
                            except:
                                description = self.driver.find_element(By.XPATH, "//div[contains(text(),'Dosje:')]/span").text.strip()
                            try:
                                estv = self.driver.find_element(By.XPATH, "//span[normalize-space()='Vrednost izbrane ponudbe (brez DDV):']/following-sibling::span[1]").text.strip()
                                self.td.data['description']  = description + f' Value of the selected offer (excluding VAT) : {estv} EURO'
                            except:
                                try:
                                    estov = self.driver.find_element(By.XPATH, "//span[normalize-space()='Skupna vrednost naročila (brez DDV):']/following-sibling::span[1]").text.strip()
                                    self.td.data['description']  = description + f' Total order value (excluding VAT) : {estov} EURO'
                                except:
                                    self.td.data['description']  = description
                            self.logger.log(message='Successfully scraped description field.',
                                                category='DEBUG')
                        except Exception as e:

                                self.td.data['description'] = "Refer Documents"
                                self.logger.log(message='Successfully scraped description field.',
                                        category='DEBUG')      
                                    

                        try:
                            closing_date = self.driver.find_element(By.XPATH, "//span[normalize-space()='Rok za prejem ponudb:']/following-sibling::span").text.strip()
                            self.td.data['closing_date'] = fn.format_date(closing_date, CLOSING_DATE_FORMAT)
                            self.logger.log(message='Successfully scraped closing_date field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.td.data['closing_date'] = fn.date_after_n_months(6,fn.get_dwt())
                            self.logger.log(message='closing_date field not found set it to after 6 month date.',
                                        category='ERROR', exception=e)

                        try:
                            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                            cpv_text = WebDriverWait(self.driver, timeout=25).until(
                                EC.presence_of_element_located((By.XPATH, "(//span[contains(text(), 'Glavna koda CPV:')])[1]")))
                            self.td.data['cpv_codes'] = cpv_text.text.strip().replace('Glavna koda CPV:','').split('-')[0].strip()
                            self.logger.log(message='Successfully scraped cpv_codes field.', category='DEBUG')

                        except Exception as e:
                            self.td.data['cpv_codes'] = "Refer Documents"
                            self.logger.log(message='cpv_codes field not found set it to "Refer Documents".',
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
                EC.presence_of_element_located((By.XPATH, "//i[@class='fa fa-chevron-right']/parent::a"))
            )
            self.driver.execute_script("arguments[0].click();", next_page_button)
            return True
        except:
            return False
        
    def parse_date(self,row=None):
        global date_matched_retry, golbal_break
        try:
            published_date = WebDriverWait(row, timeout=5).until(
                    EC.presence_of_element_located((By.XPATH, "./td[5]/span"))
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
            tander_details_link = WebDriverWait(row, timeout=30).until(
                            EC.presence_of_element_located((By.XPATH, "./td[7]/a"))
                        ).get_attribute("href")
            self.td.data['documents'] = tander_details_link
            # Open the link in a new tab using JavaScript when href link found
            self.driver.execute_script(f"window.open('{tander_details_link}', '_blank');")
            self.driver.execute_script("window.scrollBy(0, 700);")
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
        self.td.data['contact_person'] = "Refer Documents"
        self.td.data['emd'] = "Refer Documents"
        self.td.data['estimated_cost'] = "Refer Documents"
        self.td.data['regions'] = "Central Europe, Europe"
        self.td.data['funding_agency'] = "Self-Funded"

    def clean_data(self):
        # Cleaning data and additional formatting
        try:
            self.td.cleanup(filler='', translate_fields=['authority_name','address','country','tender_title','description'])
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

        self.logger.log(f"Starting data fetching between dates {self.date_after_n_days(START_DAYS_AGO,'%d.%m.%Y')} to {self.date_after_n_days(END_DAYS_AGO,'%d.%m.%Y')}.",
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
            
            click_on_select_box = WebDriverWait(self.driver, timeout=20).until(
                EC.presence_of_element_located((By.XPATH, "//div[@class='relative bg']"))
            )
            self.driver.execute_script("arguments[0].click();", click_on_select_box)
            self.logger.log(message="click on select.",category="INFO")

            prior_transparency = WebDriverWait(self.driver, timeout=20).until(
                EC.presence_of_element_located((By.XPATH, "//li[normalize-space()='Predhodna transparentnost']"))
            )
            self.driver.execute_script("arguments[0].click();", prior_transparency)
            self.logger.log(message="click on prior transparency.",category="INFO")

            click_on_select_box = WebDriverWait(self.driver, timeout=20).until(
                EC.presence_of_element_located((By.XPATH, "//div[@class='relative bg']"))
            )
            self.driver.execute_script("arguments[0].click();", click_on_select_box)
            self.logger.log(message="click on select.",category="INFO")

            select_result  = WebDriverWait(self.driver, timeout=20).until(
                EC.presence_of_element_located((By.XPATH, "//li[normalize-space()='Rezultat']"))
            )
            self.driver.execute_script("arguments[0].click();", select_result)
            print(select_result)
            self.logger.log(message="click on the result.",category="INFO")

            apply_button = WebDriverWait(self.driver, timeout=3).until(
                EC.presence_of_element_located((By.XPATH, "//button[normalize-space()='Išči']"))
            )
            self.driver.execute_script("arguments[0].scrollIntoView();", apply_button)
            time.sleep(1)  # Short delay before clicking
            self.driver.execute_script("arguments[0].click();", apply_button)
            time.sleep(2)

        except Exception as e:
            self.logger.log(message="Advance search failed",
                            category='ERROR', exception=e)
       
    def parse_table(self):
        global scrape_retries, scrape_complete,golbal_break
        MAX_RETRIES = 2
        row_index = 0
        retries = MAX_RETRIES
        time.sleep(3)
        table_rows = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_all_elements_located((By.XPATH, "//table[@class='table table-hover bg-white']/tbody/tr"))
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
                        self.ca.data['org_name'] = table_rows[row_index].find_element(By.XPATH, "./td[1]/span").text.strip()
                        self.logger.log(message='Successfully scraped org_name field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping org_name field.',
                                        category='ERROR', exception=e)

                    try:
                        self.ca.data['title'] = table_rows[row_index].find_element(By.XPATH, "./td[2]/span").text.strip()
                        self.logger.log(message='Successfully scraped title field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping title field.',
                                        category='ERROR', exception=e)

                    try:
                        self.ca.data['tender_notice_no'] = table_rows[row_index].find_element(By.XPATH,"./td[4]/span").text.strip()
                        self.logger.log(message='Successfully scraped tender_notice_no field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping tender_notice_no field.',
                                        category='ERROR', exception=e) 
                    
                    try:
                        self.ca.data['uid'] = table_rows[row_index].find_element(By.XPATH,"./td[4]/span").text.strip()
                        self.logger.log(message='Successfully scraped uid field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping uid field.',
                                        category='ERROR', exception=e)    
                               
                    details_page = self.tander_details_page(row=table_rows[row_index])
                    if details_page:        
                        try:
                            self.driver.execute_script("window.scrollBy(0, 500);")
                            postal_address =  WebDriverWait(self.driver, timeout=15).until(
                                EC.presence_of_element_located((By.XPATH, "(//span[contains(text(), 'Poštni naslov:')]/span)[1]"))
                            ).text.strip()
                            city =  WebDriverWait(self.driver, timeout=15).until(
                                EC.presence_of_element_located((By.XPATH, "(//span[contains(text(), 'Mesto: ')]/span)[1]"))
                            ).text.strip()
                            postal_code =  WebDriverWait(self.driver, timeout=15).until(
                                EC.presence_of_element_located((By.XPATH, "(//span[contains(text(), 'Poštna številka:')]/span)[1]"))
                            ).text.strip()
                            self.ca.data['org_address'] = f"{postal_address}, {city}, {postal_code}"  # if add anything add here + str
                            self.logger.log(message='Successfully scraped org_address field.',
                                            category='DEBUG')
                            
                        except Exception as e:
                            self.logger.log(message='Error scraping org_address field.',
                                            category='ERROR', exception=e)
                            
                        try:
                            self.ca.data['telephone_no'] = self.driver.find_element(By.XPATH, "(//span[contains(text(), 'Tel.:')]/span)[1]").text.strip()
                            self.logger.log(message='Successfully scraped telephone_no field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='Error scraping telephone_no field.',
                                            category='ERROR', exception=e)   
                                
                        try:
                            email = self.driver.find_element(By.XPATH, "(//span[contains(text(), 'E-naslov:')]/span)[1]").text.strip()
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
                            self.ca.data['project_location'] = self.driver.find_element(By.XPATH, "(//span[contains(text(), 'Država:')]/span)[1]").text.strip()
                            self.logger.log(message='Successfully scraped project_location field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='Error scraping project_location field.',
                                            category='ERROR', exception=e)
                            
                        try:
                            official_name = self.driver.find_element(By.XPATH, "//div[contains(text(),'D.2.3 Izbran  ponudnik')]/following-sibling::div/div[1]/span[contains(text(), 'Uradno ime: ')]/span").text.strip()
                            postal_address = self.driver.find_element(By.XPATH, "//div[contains(text(),'D.2.3 Izbran  ponudnik')]/following-sibling::div/div[3]/span[contains(text(), 'Poštni naslov:')]/span").text.strip()
                            city = self.driver.find_element(By.XPATH, "//div[contains(text(),'D.2.3 Izbran  ponudnik')]/following-sibling::div/div[4]/span[contains(text(), 'Mesto:')]/span").text.strip()
                            postal_code = self.driver.find_element(By.XPATH, "//div[contains(text(),'D.2.3 Izbran  ponudnik')]/following-sibling::div/div[5]/span[contains(text(), 'Poštna številka:')]/span").text.strip()
                            self.ca.data['contractor_details'] = f"{official_name} {postal_address} {city} {postal_code}"
                            self.logger.log(message='Successfully scraped contractor_details field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.ca.data['contractor_details'] = "Refer Documents"
                            self.logger.log(message='Successfully scraped contractor_details field.',
                                        category='WARNING')
                            
                        try:
                            self.ca.data['description'] = self.driver.find_element(By.XPATH, "(//span[contains(text(), 'Kratek opis:')]/span)[1]").text.strip()
                            self.logger.log(message='Successfully scraped description field.',
                                            category='DEBUG')
                        except Exception as e:
                            try:
                                self.ca.data['description'] = self.driver.find_element(By.XPATH, "//div[contains(text(),'Dosje:')]/span").text.strip()
                            except Exception as e:
                                self.ca.data['description'] = "Refer Documents"
                                self.logger.log(message='Successfully scraped description field.',
                                        category='WARNING')

                        try:
                            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                            cpv_text = WebDriverWait(self.driver, timeout=25).until(
                                EC.presence_of_element_located((By.XPATH, "(//span[contains(text(), 'Glavna koda CPV:')])[1]")))
                            self.ca.data['cpv_codes'] = cpv_text.text.strip().replace('Glavna koda CPV:','').split('-')[0].strip()

                            self.logger.log(message='Successfully scraped cpv_codes field.', category='DEBUG')

                        except Exception as e:
                            self.ca.data['cpv_codes'] = "Refer Documents"
                            self.logger.log(message='cpv_codes field not found set it to "Refer Documents".',
                                        category='WARNING')        
                        
                            
                        
            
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
                EC.presence_of_element_located((By.XPATH, "//i[@class='fa fa-chevron-right']/parent::a"))
            )
            self.driver.execute_script("arguments[0].click();", next_page_button)
            return True
        except:
            return False
        
    def parse_date(self,row=None):
        global date_matched_retry, golbal_break
        try:
            published_date = WebDriverWait(row, timeout=5).until(
                    EC.presence_of_element_located((By.XPATH, "./td[5]/span"))
                ).text.strip()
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
                            EC.presence_of_element_located((By.XPATH, "./td[7]/a"))
                        ).get_attribute("href")
            self.ca.data['documents'] = tander_details_link
            # Open the link in a new tab using JavaScript when href link found
            self.driver.execute_script(f"window.open('{tander_details_link}', '_blank');")
            time.sleep(3)
            self.driver.execute_script("window.scrollBy(0, 700);")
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
        self.ca.data['regions'] = "Central Europe, Europe" 
        self.ca.data['funding_agency'] = "Self-Funded"

    def clean_data(self):
        # Cleaning data and additional formatting
        try:
            self.ca.cleanup(filler='', translate_fields=['org_name','title','org_address','project_location','contractor_details','description']) #'title','description'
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
        URL = URL
        CA_Scraper()
    except Exception as e:
        logger.log(message="Error while running script.",
                   category='ERROR', exception=e)