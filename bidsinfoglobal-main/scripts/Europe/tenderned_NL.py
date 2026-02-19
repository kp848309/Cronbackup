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


URL = "https://www.tenderned.nl/aankondigingen/overzicht"
WEB_URL_NAME = "tenderned_NL"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = "%d %B %Y"
CLOSING_DATE_FORMAT = "%d %B %Y, %H:%M"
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

        self.logger.log(f"Starting data fetching between dates {self.date_after_n_days(START_DAYS_AGO,'%d %B %Y')} to {self.date_after_n_days(END_DAYS_AGO,'%d %B %Y')}.",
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
            time.sleep(5)
            publication_type = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//mat-label[normalize-space()='Publicatietype']"))
            )
            self.driver.execute_script("arguments[0].click();", publication_type)
            self.logger.log(message="click on Publication type.",category="INFO")
            time.sleep(3)
            market_consultation = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//span[normalize-space()='Marktconsultatie']"))
            )
            self.driver.execute_script("arguments[0].click();", market_consultation)
            self.logger.log(message="click on Market consultation.",category="INFO")
            time.sleep(3)

            pre_announcement = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//span[normalize-space()='Vooraankondiging']"))
            )
            self.driver.execute_script("arguments[0].click();", pre_announcement)
            self.logger.log(message="click on Pre-announcement.",category="INFO")
            time.sleep(3) 

            announcement_of_assignment = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//span[normalize-space()='Aankondiging opdracht']"))
            )
            self.driver.execute_script("arguments[0].click();", announcement_of_assignment)
            self.logger.log(message="click on Announcement of assignment.",category="INFO")
            
            time.sleep(3)

            rectification = WebDriverWait(self.driver, 15).until(
                EC.element_to_be_clickable((By.XPATH, "//mat-option[.//span[normalize-space()='Rectificatie']]"))
            )
            self.driver.execute_script("arguments[0].click();", rectification)
            self.logger.log(message="click on Rectification.",category="INFO")
            time.sleep(3)

            announcement_of_change = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//span[normalize-space()='Aankondiging van een wijziging']"))
            )
            self.driver.execute_script("arguments[0].click();", announcement_of_change)
            self.logger.log(message="click on Announcement of change.",category="INFO")
            time.sleep(3) 

            random_click = WebDriverWait(self.driver, timeout=5).until(
                EC.presence_of_element_located((By.XPATH, "//div[@class='cdk-overlay-backdrop cdk-overlay-transparent-backdrop cdk-overlay-backdrop-showing']"))
            )
            self.driver.execute_script("arguments[0].click();", random_click)
            self.logger.log(message="click on random click.",category="INFO")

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
            EC.presence_of_all_elements_located((By.XPATH, "//mat-card-header[@class='mat-mdc-card-header']/div"))
        )[-50:]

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
                        self.td.data['tender_title'] = table_rows[row_index].find_element(By.XPATH, "./mat-card-title/span/a").text.strip()
                        self.logger.log(message='Successfully scraped tender_title field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping tender_title field.',
                                        category='ERROR', exception=e) 

                    details_page = self.tander_details_page(row=table_rows[row_index])
                    if details_page:

                        try:
                            self.td.data['description'] = WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "//div[div[@blockitemtitle and normalize-space()='Omschrijving']]/following-sibling::div//span[normalize-space()]"))).text.strip()
                            self.logger.log(message='Successfully scraped description field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='Error scraping description field.',
                                            category='ERROR', exception=e)

                        try:
                            closing_date = self.driver.find_element(By.XPATH, "//div[normalize-space()='Sluitingsdatum']/parent::div/div[2]/div").text.strip()
                            closing_date = self.convert_to_english_date(closing_date)
                            self.td.data['closing_date'] = fn.format_date(closing_date, CLOSING_DATE_FORMAT)
                            self.logger.log(message='Successfully scraped closing_date field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.td.data['closing_date'] = fn.date_after_n_months(6,fn.get_dwt()) #Use only if mentioned in the document
                            self.logger.log(message='The closing_date field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING') 

                        try:
                            self.td.data['tender_no'] =  self.driver.find_element(By.XPATH, "//div[normalize-space()='TenderNed-kenmerk']/parent::div/div[2]/div").text.strip()
                            self.logger.log(message='Successfully scraped tender_no field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='Error scraping tender_no field.',
                                            category='ERROR', exception=e) 

                        try:
                            self.td.data['uid'] =  self.driver.find_element(By.XPATH, "//div[normalize-space()='TenderNed-kenmerk']/parent::div/div[2]/div").text.strip()
                            self.logger.log(message='Successfully scraped uid field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='Error scraping uid field.',
                                            category='ERROR', exception=e)
                        try:
                            publication = WebDriverWait(self.driver, timeout=10).until(
                                EC.presence_of_element_located((By.XPATH, "//span[normalize-space()='Publicatie' and @class='mdc-tab__text-label']"))
                            )
                            self.driver.execute_script("arguments[0].click();", publication)
                            self.logger.log(message="click on  Publication.",category="DEBUG")
                        except Exception as e:
                            self.logger.log(message="Something wrong click on  Publication.",
                                category='WARNING')                  

                        if publication:
                            try:
                                self.td.data['authority_name'] = WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "(//tr[td/span[normalize-space(text())='Officiële naam']]/td[2]/span[@class='value'])[1]"))).text.strip()
                                self.logger.log(message='Successfully scraped authority_name field.',
                                                category='DEBUG')
                            except Exception as e:
                                self.td.data['authority_name'] = "Refer Documents"
                                self.logger.log(message='The authority_name field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')
                        try:
                            organizations = WebDriverWait(self.driver, timeout=10).until(
                                EC.presence_of_element_located((By.XPATH, "//span[normalize-space()='Organisaties']"))
                            )
                            self.driver.execute_script("arguments[0].click();", organizations)
                            self.driver.execute_script("window.scrollBy(0, 700);")    
                            self.logger.log(message="click on  organizations.",category="DEBUG")
                        except Exception as e:
                            self.logger.log(message="Something wrong click on  organizations.",
                                category='WARNING')                          
                        if organizations:        
                            try:
                                self.driver.execute_script("window.scrollBy(0, 200);")    
                                postal_address = self.driver.find_element(By.XPATH, "(//tr[td/span[normalize-space()='Postadres']]/td[2]/span[@class='value'])[1]").text.strip()
                                city = self.driver.find_element(By.XPATH, "(//tr[td/span[normalize-space()='Stad']]/td[2]/span[@class='value'])[1]").text.strip()
                                postcode = self.driver.find_element(By.XPATH, "(//tr[td/span[normalize-space()='Postcode']]/td[2]/span[@class='value'])[1]").text.strip()

                                # Fixed: Get the two separate parts
                                land_subdivision = self.driver.find_element(
                                    By.XPATH, "(//tr[td/span[normalize-space()='Onderverdeling land (NUTS)']]/td/span[@class='dynamic-label'])[1]"
                                ).text.strip()

                                nuts = self.driver.find_element(
                                    By.XPATH, "(//tr[td/span[contains(text(), 'Onderverdeling land (NUTS)')]]/td[2]/span[@class='value'])[1]"
                                ).text.strip()

                                
                                country = self.driver.find_element(By.XPATH, "(//tr[td/span[contains(text(), 'Land')]]/td[2])[3]").text.strip()
                                if country == "":
                                    country = "Nederland"
                                else:
                                    country = country       

                                self.td.data['address'] = f"{postal_address}, {city}, {postcode}, {land_subdivision}, {nuts}, {country}"
                                self.logger.log(message='Successfully scraped address field.', category='DEBUG')

                            except Exception as e:
                                self.td.data['address'] = "Refer Documents"
                                self.logger.log(message='The closing_date field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')

                                                            
                            try:
                                self.td.data['telephone'] = self.driver.find_element(By.XPATH, "(//tr[td/span[normalize-space()='Telefoon']]/td[2]/span[normalize-space()])[1]").text.strip()
                                self.logger.log(message='Successfully scraped telephone field.',
                                                category='DEBUG')
                            except Exception as e:
                                self.td.data['telephone'] = "Refer Documents"
                                self.logger.log(message='The telephone field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')
                                                
                            try:
                                email = self.driver.find_element(By.XPATH, "(//tr[td/span[normalize-space()='E-mail']]/td[2]/span[normalize-space()])[1]").text.strip()
                                if email and fn.is_valid_email(email):
                                    self.td.data['email'] = email
                                else:
                                    self.td.data['email'] = 'Refer Documents' 
                                self.logger.log(message='Successfully scraped email field.',
                                                category='DEBUG')
                            except Exception as e:
                                self.td.data['email'] = "Refer Documents"
                                self.logger.log(message='The email field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')

                            try:
                                # time.sleep(5)
                                self.td.data['contact_person'] = self.driver.find_element(By.XPATH, "(//tr[td/span[normalize-space()='Contactpunt']]/td[2]/span[normalize-space()])[1]").text.strip()
                                self.logger.log(message='Successfully scraped contact_person field.',
                                                category='DEBUG')
                            except Exception as e:
                                self.td.data['contact_person'] = "Refer Documents"
                                self.logger.log(message='The contact_person field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')                       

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
            self.driver.execute_script("window.scrollBy(0, 700);")    
            next_page_button = WebDriverWait(self.driver, timeout=5).until(
                EC.presence_of_element_located((By.XPATH, "(//span[normalize-space()='Laad meer'])[1]"))
            )
            self.driver.execute_script("arguments[0].click();", next_page_button)
            return True
        except:
            return False
        
    def convert_to_english_date(self,date_string):
        # Month translation dictionary (Dutch → English)
        dutch_months = {
            "jan.": "January",
            "feb.": "February",
            "mrt.": "March",
            "apr.": "April",
            "mei":  "May",
            "jun.": "June",
            "jul.": "July",
            "aug.": "August",
            "sep.": "September",
            "okt.": "October",
            "nov.": "November",
            "dec.": "December"
        }

        # Step 1: Trim and isolate the date part
        date_part = date_string.split(" - ")[0].strip()  # e.g. "6 apr. 2025"

        # Step 2: Replace Dutch month with English
        for dutch, english in dutch_months.items():
            if dutch in date_part:
                date_part = date_part.replace(dutch, english)
                break  # only one month will match

        return date_part

    def parse_date(self,row=None):
        global date_matched_retry, golbal_break
        try:
            published_date = WebDriverWait(row, timeout=5).until(
                    EC.presence_of_element_located((By.XPATH, "./mat-card-subtitle/div[2]"))
                ).text.strip()
            
            published_date = self.convert_to_english_date(published_date)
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
            tander_details_link = WebDriverWait(row, timeout=5).until(
                            EC.presence_of_element_located((By.XPATH, "./mat-card-title/span/a"))
                        ).get_attribute("href")
            self.td.data['documents'] = tander_details_link
            # Open the link in a new tab using JavaScript when href link found
            self.driver.execute_script(f"window.open('{tander_details_link}', '_blank');")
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
        self.td.data['country'] = "Netherlands"
        self.td.data['emd'] = "Refer Documents"
        self.td.data['estimated_cost'] = "Refer Documents"
        self.td.data['regions'] = "Western Europe, Europe"
        self.td.data['sectors'] = "Refer Documents"
        self.td.data['cpv_codes'] = "Refer Documents"
        self.td.data['funding_agency'] = "Self-Funded"

    def clean_data(self):
        # Cleaning data and additional formatting
        try:
            self.td.cleanup(filler='', translate_fields=['tender_title', 'description','authority_name','address','contact_person'])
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

        self.logger.log(f"Starting data fetching between dates {self.date_after_n_days(START_DAYS_AGO,'%d %B %Y')} to {self.date_after_n_days(END_DAYS_AGO,'%d %B %Y')}.",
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

            publication_type = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//mat-label[normalize-space()='Publicatietype']"))
            )
            self.driver.execute_script("arguments[0].click();", publication_type)
            self.logger.log(message="click on Publication type.",category="INFO")
            time.sleep(3)
            
            announcement_of_awarded_contract = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//span[normalize-space()='Aankondiging gegunde opdracht']"))
            )
            self.driver.execute_script("arguments[0].click();", announcement_of_awarded_contract)
            self.logger.log(message="click on Announcement of awarded contract.",category="INFO")
            time.sleep(3)

            random_click = WebDriverWait(self.driver, timeout=5).until(
                EC.presence_of_element_located((By.XPATH, "//div[@class='cdk-overlay-backdrop cdk-overlay-transparent-backdrop cdk-overlay-backdrop-showing']"))
            )
            self.driver.execute_script("arguments[0].click();", random_click)
            self.logger.log(message="click on random click.",category="INFO")
            time.sleep(3)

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
            EC.presence_of_all_elements_located((By.XPATH, "//mat-card-header[@class='mat-mdc-card-header']/div"))
        )[-50:]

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
                # time.sleep(2)

                date_in_range = self.parse_date(row=table_rows[row_index])
                if date_in_range:
                    try:
                        self.ca.data['title'] = table_rows[row_index].find_element(By.XPATH, "./mat-card-title/span/a").text.strip()
                        self.logger.log(message='Successfully scraped title field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.ca.data['title'] = "Refer Documents"
                        self.logger.log(message='The title field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')

                    details_page = self.tander_details_page(row=table_rows[row_index])
                    if details_page:
                        try:
                            self.ca.data['description'] = WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "//div[div[@blockitemtitle and normalize-space()='Omschrijving']]/following-sibling::div//span[normalize-space()]"))).text.strip()
                            self.logger.log(message='Successfully scraped description field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.ca.data['description'] = "Refer Documents"
                            self.logger.log(message='The description field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')

                        try:
                            self.ca.data['tender_notice_no'] = self.driver.find_element(By.XPATH, "//div[normalize-space()='TenderNed-kenmerk']/parent::div/div[2]/div").text.strip()
                            self.logger.log(message='Successfully scraped tender_notice_no field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.ca.data['tender_notice_no'] = "Refer Documents"
                            self.logger.log(message='The tender_notice_no field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')

                        try:
                            self.ca.data['uid'] = self.driver.find_element(By.XPATH, "//div[normalize-space()='TenderNed-kenmerk']/parent::div/div[2]/div").text.strip()
                            self.logger.log(message='Successfully scraped uid field.',
                                            category='DEBUG')
                        except Exception as e:
                            self.ca.data['uid'] = "Refer Documents"
                            self.logger.log(message='The uid field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')

                        try:
                            publication = WebDriverWait(self.driver, timeout=10).until(
                                EC.presence_of_element_located((By.XPATH, "//span[normalize-space()='Publicatie' and @class='mdc-tab__text-label']"))
                            )
                            self.driver.execute_script("arguments[0].click();", publication)
                            self.logger.log(message="click on  Publication.",category="DEBUG")
                        except Exception as e:
                            self.logger.log(message="Something wrong click on  Publication.",
                                category='WARNING')    

                        if publication:                                
                        
                            try:
                                self.ca.data['org_name'] = WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "(//tr[td/span[normalize-space(text())='Officiële naam']]/td[2]/span[@class='value'])[1]"))).text.strip()
                                self.logger.log(message='Successfully scraped org_name field.',
                                                category='DEBUG')
                            except Exception as e:
                                self.ca.data['org_name'] = "Refer Documents"
                                self.logger.log(message='The org_name field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')

                            try:
                                organizations = WebDriverWait(self.driver, timeout=10).until(
                                    EC.presence_of_element_located((By.XPATH, "//span[normalize-space()='Organisaties']"))
                                )
                                self.driver.execute_script("arguments[0].click();", organizations)
                                self.driver.execute_script("window.scrollBy(0, 700);")    
                                self.logger.log(message="click on  organizations.",category="DEBUG")
                            except Exception as e:
                                self.logger.log(message="Something wrong click on  organizations.",
                                    category='WARNING')
                                      
                            if organizations:    
                                try:
                                    self.driver.execute_script("window.scrollBy(0, 200);")    
                                    postal_address = self.driver.find_element(By.XPATH, "(//tr[td/span[normalize-space()='Postadres']]/td[2]/span[@class='value'])[1]").text.strip()
                                    city = self.driver.find_element(By.XPATH, "(//tr[td/span[normalize-space()='Stad']]/td[2]/span[@class='value'])[1]").text.strip()
                                    postcode = self.driver.find_element(By.XPATH, "(//tr[td/span[normalize-space()='Postcode']]/td[2]/span[@class='value'])[1]").text.strip()

                                    # Fixed: Get the two separate parts
                                    land_subdivision = self.driver.find_element(
                                        By.XPATH, "(//tr[td/span[normalize-space()='Onderverdeling land (NUTS)']]/td/span[@class='dynamic-label'])[1]"
                                    ).text.strip()

                                    nuts = self.driver.find_element(
                                        By.XPATH, "(//tr[td/span[contains(text(), 'Onderverdeling land (NUTS)')]]/td[2]/span[@class='value'])[1]"
                                    ).text.strip()

                                    
                                    country = self.driver.find_element(By.XPATH, "(//tr[td/span[contains(text(), 'Land')]]/td[2])[3]").text.strip()
                                    if country == "":
                                        country = "Nederland"
                                    else:
                                        country = country       

                                    self.ca.data['org_address'] = f"{postal_address}, {city}, {postcode}, {land_subdivision}, {nuts}, {country}"
                                    self.logger.log(message='Successfully scraped org_address field.', category='DEBUG')

                                except Exception as e:
                                    self.ca.data['org_address'] = "Refer Documents"
                                    self.logger.log(message='The org_address field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')
                                    
                                try:
                                    self.ca.data['telephone_no'] = self.driver.find_element(By.XPATH, "(//tr[td/span[normalize-space()='Telefoon']]/td[2]/span[normalize-space()])[1]").text.strip()
                                    self.logger.log(message='Successfully scraped telephone_no field.',
                                                    category='DEBUG')
                                except Exception as e:
                                    self.ca.data['telephone_no'] = "Refer Documents"
                                    self.logger.log(message='The telephone_no field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')   
                                                
                                try:
                                    email = self.driver.find_element(By.XPATH, "(//tr[td/span[normalize-space()='E-mail']]/td[2]/span[normalize-space()])[1]").text.strip()
                                    if email and fn.is_valid_email(email):
                                        self.ca.data['email'] = email
                                    else:
                                        self.ca.data['email'] = 'Refer Documents'  
                                    self.logger.log(message='Successfully scraped email field.',
                                                    category='DEBUG')
                                except Exception as e:
                                    self.ca.data['email'] = "Refer Documents"
                                    self.logger.log(message='The email field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')

                                try:
                                    self.ca.data['contact_person'] = self.driver.find_element(By.XPATH, "(//tr[td/span[normalize-space()='Contactpunt']]/td[2]/span[normalize-space()])[1]").text.strip()
                                    self.logger.log(message='Successfully scraped contact_person field.',
                                                    category='DEBUG')
                                except Exception as e:
                                    self.ca.data['contact_person'] = "Refer Documents"
                                    self.logger.log(message='The contact_person field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')

                                try:
                                    results = WebDriverWait(self.driver, timeout=10).until(
                                        EC.presence_of_element_located((By.XPATH, "//span[normalize-space()='Resultaten']"))
                                    )
                                    self.driver.execute_script("arguments[0].click();", results)
                                    self.driver.execute_script("window.scrollBy(0, 700);")    
                                    self.logger.log(message="click on  Results.",category="DEBUG")
                                except Exception as e:
                                    self.logger.log(message="Something wrong click on  Results.",
                                        category='ERROR', exception=e)

                                if results:
                                    try:
                                        contractor_details_tag1 = self.driver.find_element(By.XPATH, "//tr[td/span[normalize-space()='Waarde van de aanbesteding']]/td[2]//span[normalize-space()][1]").text.strip()
                                        contractor_details_tag2 = self.driver.find_element(By.XPATH, "//tr[td/span[normalize-space()='Waarde van de aanbesteding']]/td[2]//span[normalize-space()][3]").text.strip()
                                        self.ca.data['contractor_details'] = f"{contractor_details_tag1} {contractor_details_tag2}"
                                        self.logger.log(message='Successfully scraped contractor_details field.',
                                                        category='DEBUG')
                                    except Exception as e:
                                        self.ca.data['contractor_details'] = "Refer Documents"
                                        self.logger.log(message='The contractor_details field could not be retrieved, so the value has been set to Refer to Documents.', category='WARNING')
                                    
                        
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
                

                # try:
                #     scrol_down = self.driver.execute_script("window.scrollBy(0, 55);")
                #     self.logger.log(message=f'Page Scroll Down to 55px',
                #             category='INFO')
                #     time.sleep(1)
                # except:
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
            self.driver.execute_script("window.scrollBy(0, 700);")    
            next_page_button = WebDriverWait(self.driver, timeout=5).until(
                EC.presence_of_element_located((By.XPATH, "(//span[normalize-space()='Laad meer'])[1]"))
            )
            self.driver.execute_script("arguments[0].click();", next_page_button)
            return True
        except:
            return False

    def convert_to_english_date(self,date_string):
        # Month translation dictionary (Dutch → English)
        dutch_months = {
            "jan.": "January",
            "feb.": "February",
            "mrt.": "March",
            "apr.": "April",
            "mei":  "May",
            "jun.": "June",
            "jul.": "July",
            "aug.": "August",
            "sep.": "September",
            "okt.": "October",
            "nov.": "November",
            "dec.": "December"
        }

        # Step 1: Trim and isolate the date part
        date_part = date_string.split(" - ")[0].strip()  # e.g. "6 apr. 2025"

        # Step 2: Replace Dutch month with English
        for dutch, english in dutch_months.items():
            if dutch in date_part:
                date_part = date_part.replace(dutch, english)
                break  # only one month will match

        return date_part

    def parse_date(self,row=None):
        global date_matched_retry, golbal_break
        try:
            published_date = WebDriverWait(row, timeout=5).until(
                    EC.presence_of_element_located((By.XPATH, "./mat-card-subtitle/div[2]"))
                ).text.strip()
            published_date = self.convert_to_english_date(published_date)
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
                            EC.presence_of_element_located((By.XPATH, "./mat-card-title/span/a"))
                        ).get_attribute("href")
            self.ca.data['documents'] = tander_details_link
            # Open the link in a new tab using JavaScript when href link found
            self.driver.execute_script(f"window.open('{tander_details_link}', '_blank');")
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
        self.ca.data['big_ref_no'] = "Refer Documents"
        self.ca.data['project_location'] = "Netherlands"
        self.ca.data['cpv_codes'] = "Refer Documents"
        self.ca.data['sectors'] = "Refer Documents"
        self.ca.data['regions'] = "Western Europe, Europe"
        self.ca.data['funding_agency'] = "Self-Funded"

    def clean_data(self):
        # Cleaning data and additional formatting
        try:
            self.ca.cleanup(filler='', translate_fields=['org_name', 'org_address', 'title', 'description', 'contact_person']) #'title','description'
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
        
        
        