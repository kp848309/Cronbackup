import time
import warnings
import logging
import re
import random
from dateutil import parser
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from datetime import date, datetime, timedelta
from bidsinfoglobal import bigclass, functions as fn, output_json, logs, config


URL = "https://www.had.de/onlinesuche_einfach.html"
WEB_URL_NAME = "Had_de_DE"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = "%Y/%m/%d"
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
                agent = "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/87.0.4280.88 Safari/537.36"  
                self.driver = fn.init_chrome_driver(options_list=["--headless=new",agent,"--start-maximized","--window-size=1920,1080"])#'--headless','--ignore-certificate-errors','--allow-running-insecure-content','--disable-web-security','--log-level=3' ## when script final make it headless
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
            element = WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.XPATH, "//input[@value='20']")))
            self.driver.execute_script("arguments[0].click();", element)
            self.logger.log("click on 20 page count.", category='INFO')   


            apply_button = WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.XPATH, "//input[@class='Bigsubmit']")))
            self.driver.execute_script("arguments[0].click();", apply_button) 
            self.logger.log(message="click on apply button",category="INFO")

            time.sleep(2)
            self.logger.log(message=f"search setup done successfully.",
                                category='INFO')

        except Exception as e:
            self.logger.log(message="Advance search faild",
                            category='ERROR', exception=e)

    def extract_data(self,text):
        data = {}
        
        # Extract 'Offizielle Bezeichnung'
        authority_name_match = re.search(r'Offizielle Bezeichnung:(.*?)\n', text)
        data['authority_name'] = authority_name_match.group(1).strip() if authority_name_match else None

        # Extract 'Telefon'
        telephone_match = re.search(r'Telefon:([\d\s\-/+]+)', text)
        data['telephone'] = telephone_match.group(1).strip() if telephone_match else None

        # Extract 'Fax'
        fax_match = re.search(r'Fax:([\d\s\-/+]+)', text)
        data['fax_no'] = fax_match.group(1).strip() if fax_match else None

        # Extract 'Straße'
        street_match = re.search(r'Straße:(.*?)\n', text)
        street = street_match.group(1).strip() if street_match else None

        # Extract 'Stadt/Ort'
        city_match = re.search(r'Stadt/Ort:(.*?)\n', text)
        city = city_match.group(1).strip() if city_match else None

        # Extract 'Land'
        country_match = re.search(r'Land:(.*?)\n', text)
        country = country_match.group(1).strip() if country_match else None

        # Combine address fields
        data['address'] = f"{street}, {city}, {country}" if street and city and country else None

        return data

    #done
    def parse_table(self):
        MAX_RETRIES = 2
        row_index = 0
        retries = MAX_RETRIES
        time.sleep(3)
        table_rows = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_all_elements_located((By.XPATH, "//div[@id='innerframe']/table/tbody/tr"))
        )[1:-1]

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
                date_in_range = self.parse_date(row=table_rows[row_index])
                if date_in_range:

                    try:
                        closing_date = table_rows[row_index].find_element(By.XPATH, "./td[3]").text.strip().split('\n')[1].strip()
                        # closing_date = self.convert_to_standard_date(closing_date)
                        self.td.data['closing_date'] = fn.format_date(closing_date, '%d.%m.%Y')
                        self.logger.log(message='Successfully scraped closing_date field.',category='DEBUG')
                    except Exception as e:
                        self.td.data['closing_date'] = fn.date_after_n_months(6,fn.get_dwt()) #Use only if mentioned in the document
                        self.logger.log(message='closing_date field not found set it to after 6 month date.',category='WARNING')   

                    self.td.data['documents'] = self.url
                    # url =WebDriverWait(table_rows[row_index], timeout=10).until(EC.presence_of_element_located((By.XPATH, "./td[1]/form/table//input")))
                    details_page = self.tander_details_page(xpath="./td[1]/form/table//input",row=table_rows[row_index])
                    print(self.driver.current_url)
                    try:
                        self.td.data['authority_name'] = WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "(//span[normalize-space()='Offizielle Bezeichnung'])[1]/following-sibling::span[2]"))).text.strip()
                        self.logger.log(message='Successfully scraped authority_name field.',category='DEBUG')
                    except Exception as e:
                        try:
                            ot_data = self.driver.find_element(By.XPATH, "//td[contains(text(),'Offizielle Bezeichnung:')]").text.strip()
                            final_ot_data = self.extract_data(ot_data)
                            print('final_ot_data',final_ot_data)
                            self.td.data['authority_name'] = final_ot_data['authority_name']
                            self.td.data['telephone'] = final_ot_data['telephone']
                            self.td.data['address'] = final_ot_data['address']  
                            self.td.data['fax_number'] = final_ot_data['fax_no']
                            self.logger.log(message='Successfully scraped authority_name field.',category='DEBUG')
                        except Exception as e:
                            self.logger.log(message='Error scraping authority_name field.',category='ERROR', exception=e)
                        
                    try:
                        if not self.td.data['address']:
                            st = self.driver.find_element(By.XPATH, "(//span[normalize-space()='Postanschrift'])[1]/following-sibling::span[2]").text.strip()
                            ct = self.driver.find_element(By.XPATH, "(//span[normalize-space()='Stadt'])[1]/following-sibling::span[2]").text.strip()
                            poco = self.driver.find_element(By.XPATH, "(//span[normalize-space()='Postleitzahl'])[1]/following-sibling::span[2]").text.strip()
                            co = self.driver.find_element(By.XPATH, "(//span[normalize-space()='Land'])[1]/following-sibling::span[2]").text.strip()
                            self.td.data['address'] = f"{st}, {ct}, {poco}, {co}"  # if add anything add here + str
                        self.logger.log(message='Successfully scraped address field.',category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping address field.',category='ERROR', exception=e)
                        
                    try:
                        if not self.td.data['telephone']:
                            self.td.data['telephone'] = self.driver.find_element(By.XPATH, "(//span[normalize-space()='Telefon'])[1]/following-sibling::span[2]").text.strip()
                        self.logger.log(message='Successfully scraped telephone field.',category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='telephone no not found set to refer docs.',category='WARNING')   
                        
                    try:
                        if not self.td.data['fax_number']:
                            self.td.data['fax_number'] = self.driver.find_element(By.XPATH, "(//span[normalize-space()='Fax'])[1]/following-sibling::span[2]").text.strip()
                        self.logger.log(message='Successfully scraped fax_number field.',category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='fax_number no not found set to refer docs.',category='WARNING')   
                                           
                    try:
                        try:
                            email = self.driver.find_element(By.XPATH, "(//span[normalize-space()='E-Mail'])[1]/following-sibling::span[2]").text.strip()
                        except:
                            email = self.driver.find_element(By.XPATH, "//td[contains(text(),'Offizielle Bezeichnung:')]//a[1]").text.strip()
                        if email and fn.is_valid_email(email):
                            self.td.data['email'] = email
                        else:
                            self.td.data['email'] = 'Refer Documents'
                        self.logger.log(message='Successfully scraped email field.',category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping email field.', category='ERROR', exception=e)

                    try:
                        try:
                            self.td.data['tender_title'] = self.driver.find_element(By.XPATH, "(//span[normalize-space()='Titel'])[1]/following-sibling::span[2]").text.strip()
                        except:
                            self.td.data['tender_title'] = self.driver.find_element(By.XPATH, "//b[normalize-space()='Art und Umfang der Leistung:']/parent::td").text.split('.')[0].replace('Art und Umfang der Leistung:','').strip()
                        self.logger.log(message='Successfully scraped tender_title field.',category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='tender_title  not found set to refer docs.',category='WARNING')               
                        
                    try:
                        try:
                            self.td.data['description'] = self.driver.find_element(By.XPATH, "(//span[normalize-space()='Beschreibung'])[1]/following-sibling::span[2]").text.strip()
                        except:
                            self.td.data['description'] = self.driver.find_element(By.XPATH, "//b[normalize-space()='Art und Umfang der Leistung:']/parent::td").text.strip()
                        self.logger.log(message='Successfully scraped description field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='description not found set to refer docs.',category='WARNING')   

                    try:
                        self.td.data['tender_no'] =  self.driver.find_element(By.XPATH, "//td[b[normalize-space()='HAD-Referenz-Nr.:']]").text.strip().replace('HAD-Referenz-Nr.:','').strip()
                        self.logger.log(message='Successfully scraped tender_no field.',category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping tender_no field.',category='ERROR', exception=e)      
                        
          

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
            published_date = WebDriverWait(row, timeout=15).until(
                    EC.presence_of_element_located((By.XPATH, "./td[3]"))
                ).text.strip().split('\n')[0].strip()
            published_date = fn.format_date(published_date, '%d.%m.%Y')
            published_date = self.convert_to_standard_date(published_date)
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
                # Perform Ctrl + Click (Cmd + Click for Mac)
                # ActionChains(self.driver).key_down(Keys.CONTROL).click(element).key_up(Keys.CONTROL).perform()
                # Open the button click event in a new tab using JavaScript
                self.driver.execute_script("""
                    var event = new MouseEvent('click', { 
                        bubbles: true, 
                        cancelable: true, 
                        view: window, 
                        ctrlKey: true  // Simulates Ctrl key press
                    }); 
                    arguments[0].dispatchEvent(event);
                """, element)
                self.logger.log("Navigating to details page.", category='INFO')   
            self.goto_tab(-1)     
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
        self.td.data['country'] = "Germany"
        self.td.data['regions'] = "Western Europe, Europe"
        self.td.data['funding_agency'] = "Self-Funded"

    def convert_to_standard_date(self,date_text):
        try:
            # Remove ordinal suffixes (st, nd, rd, th)
            try:
                cleaned_date_text = re.sub(r'(\d+)(st|nd|rd|th)', r'\1', date_text)
                # Parse the cleaned date string
                parsed_date = parser.parse(cleaned_date_text)
            except:
                # #print(("we inside extrect")
                # If parsing fails, try the original date text
                parsed_date = parser.parse(date_text)
            return str(parsed_date.strftime("%Y/%m/%d"))
        except Exception as e:
            return None
        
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
            element = WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.XPATH, "//input[@value='20 Einträge -->']")))
            self.driver.execute_script("arguments[0].click();", element)
            self.start_page +=1
            self.logger.log(f'Successfully move to page. {self.start_page}', category='INFO')
            return True
        except Exception as e:
            self.logger.log(message=f'Error move to page. {self.start_page}',
                                        category='CRITICAL', exception=e)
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