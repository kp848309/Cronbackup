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


URL = "https://www.ejn.gov.ba/Announcement/Search"
WEB_URL_NAME = "Ejngov_BA"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = '%d.%m.%Y.'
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
                self.driver = fn.init_chrome_driver(options_list=["user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/87.0.4280.88 Safari/537.36",'--headless'])#'--headless','--ignore-certificate-errors','--allow-running-insecure-content','--disable-web-security','--log-level=3' ## when script final make it headless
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
            
            #select language button
            element = WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.XPATH, "//li[@class='dropdown']")))
            self.driver.execute_script("arguments[0].click();", element)
            self.logger.log("click on change language button.", category='INFO')  

            element = WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.XPATH, "//a[normalize-space()='English']")))
            self.driver.execute_script("arguments[0].click();", element)
            self.logger.log("click on change English language.", category='INFO')   

            try:
                element = WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.XPATH, "//button[normalize-space()='Da']")))
                self.driver.execute_script("arguments[0].click();", element)
                self.logger.log("click on popup button.", category='INFO')   
                fn.load_page(self.driver, url=self.url)
                time.sleep(5)
            except:
                pass
            
            element = WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.XPATH, "//a[@id='advancedSearch']")))
            self.driver.execute_script("arguments[0].click();", element)
            self.logger.log("click on advanced Search.", category='INFO')   
            
            element = WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.XPATH, "//input[@type='checkbox']")))
            self.driver.execute_script("arguments[0].click();", element)
            self.logger.log("Tick on Show only active actions", category='INFO')   

            

            apply_button = WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.XPATH,"//a[span[normalize-space()='Search']]" )))
            self.driver.execute_script("arguments[0].click();", apply_button) 
            self.logger.log(message="click on apply button",category="INFO")

            time.sleep(2)
            self.logger.log(message=f"search setup done successfully.",
                                category='INFO')

        except Exception as e:
            self.logger.log(message="Advance search faild",
                            category='ERROR', exception=e)
        #page_count_setup
        self.select_page_count()
    
    #done
    def select_page_count(self):
        '''impliment this on serch setup'''
        try:
            page_option = WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.XPATH, "//select[@class='ng-pristine ng-untouched ng-valid ng-not-empty']")))
            self.driver.execute_script("arguments[0].click();", page_option)  
            select = Select(page_option)  #Select object from the dropdown element
            select.select_by_value("number:20") # Select the option with value '50'
            self.logger.log(message="pange count update to 20 successfully.")
        except Exception as e:
            self.logger.log(message="Error updateing page par data limit",
                            category='ERROR', exception=e)
   
    #done
    def parse_table(self):
        MAX_RETRIES = 2
        row_index = 0
        retries = MAX_RETRIES
        time.sleep(3)
        table_rows = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_all_elements_located((By.XPATH, "//table[@class='table table-striped table-condensed table-hover']/tbody/tr"))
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
                date_in_range = self.parse_date(row=table_rows[row_index])
                if date_in_range:

                    try:
                        self.td.data['authority_name'] = WebDriverWait(table_rows[row_index], timeout=10).until(EC.presence_of_element_located((By.XPATH, "./td[6]"))).text.strip()
                        self.logger.log(message='Successfully scraped authority_name field.',category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping authority_name field.',category='ERROR', exception=e)

                    try:
                        self.td.data['tender_title'] = self.td.data['description'] = table_rows[row_index].find_element(By.XPATH, "./td[5]").text.strip()
                        self.logger.log(message='Successfully scraped tender_title, description fields.',category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping tender_title, description fields.',category='ERROR', exception=e) 

                    try:
                        self.td.data['tender_no'] =  table_rows[row_index].find_element(By.XPATH, "./td[3]").text.strip()
                        self.logger.log(message='Successfully scraped tender_no field.',category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping tender_no field.',category='ERROR', exception=e)    

                    element1 = WebDriverWait(table_rows[row_index], 10).until(EC.presence_of_element_located((By.XPATH, "./td[9]//button")))
                    self.driver.execute_script("arguments[0].click();", element1)
                    element2 = WebDriverWait(table_rows[row_index], 10).until(EC.presence_of_element_located((By.XPATH, ".//a[@ng-click='view(row.id)']")))
                    self.driver.execute_script("arguments[0].click();", element2)
                    element3 = WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.XPATH, "//iframe[@class='announcement-placeholder']"))).get_attribute('src')
                    self.td.data['documents'] = url = element3
                    details_page = self.tander_details_page(url=url)


                    try:
                        try:
                            tel_main = WebDriverWait(self.driver, 10).until(EC.visibility_of_element_located((By.XPATH, "(//div[span[contains(normalize-space(),'Telefon')]])[2]")))
                        except:
                            tel_main = WebDriverWait(self.driver, 10).until(EC.visibility_of_element_located((By.XPATH, "(//div[span[contains(normalize-space(),'Телефон')]])[2]")))
                        # Scroll the element into view
                        self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", tel_main)
                        tel_main = tel_main.get_attribute('style').split(';')[1].replace(': ',':').strip()           
                        self.td.data['telephone'] = WebDriverWait(self.driver, 10).until(EC.visibility_of_element_located((By.XPATH, f"(//div[contains(@style,'{tel_main}')])[2]"))).text.strip()
                        # print('telephone',self.td.data['telephone'])  #.text.strip()
                        self.logger.log(message='Successfully scraped telephone field.',category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping telephone field.',category='ERROR', exception=e)   
                        
                    try:
                        try:
                            tel_main = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'Faks')]])[2]")
                        except:
                            tel_main = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'Факс')]])[2]")
                        # Scroll the element into view
                        self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", tel_main)
                        tel_main = tel_main.get_attribute('style').split(';')[1].replace(': ',':').strip()           
                        self.td.data['fax_number'] = WebDriverWait(self.driver, 10).until(EC.visibility_of_element_located((By.XPATH, f"(//div[contains(@style,'{tel_main}')])[2]"))).text.strip()
                        #print('fax_number',self.td.data['fax_number'])  #.text.strip()
                        self.logger.log(message='Successfully scraped fax_number field.',category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping fax_number field.',category='ERROR', exception=e)   
                        
                        
                    try:
                        try:
                            tel_main = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'Elektronska pošta')]])[1]")
                        except:
                            tel_main = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'Електронска пошта')]])[1]")                           
                        # Scroll the element into view
                        self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", tel_main)
                        tel_main = tel_main.get_attribute('style').split(';')[1].replace(': ',':').strip()           
                        self.td.data['email'] = WebDriverWait(self.driver, 10).until(EC.visibility_of_element_located((By.XPATH, f"(//div[contains(@style,'{tel_main}')])[2]"))).text.strip()
                        #print('email',self.td.data['email'])  #.text.strip()
                        self.logger.log(message='Successfully scraped email field.',category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping email field.',category='ERROR', exception=e)   
                        
                        
                    try:
                        try:
                            address = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'Adresa')]])[2]")
                            postal_code = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'Poštanski broj')]])[1]")
                            city = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'Općina/Grad')]])[1]")
                        except:
                            address = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'Адреса')]])[2]")
                            postal_code = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'Поштански број')]])[1]")
                            city = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'Опћина/Град')]])[1]")
                        # Scroll the element into view
                        self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", address)
                        address = address.get_attribute('style').split(';')[1].replace(': ',':').strip()   
                        postal_code = postal_code.get_attribute('style').split(';')[1].replace(': ',':').strip()   
                        city = city.get_attribute('style').split(';')[1].replace(': ',':').strip()   

                        address = self.driver.find_element(By.XPATH, f"(//div[contains(@style,'{address}')])[2]").text.strip()
                        postal_code = self.driver.find_element(By.XPATH, f"(//div[contains(@style,'{postal_code}')])[2]").text.strip()
                        city = self.driver.find_element(By.XPATH, f"(//div[contains(@style,'{city}')])[2]").text.strip()
                        full_address =  address + postal_code + city
                        self.td.data['address'] = full_address + ' Bosnia and Herzegovina'      
                        
                        #print('address',self.td.data['address'])  #.text.strip()
                        self.logger.log(message='Successfully scraped address field.',category='DEBUG')
                    except Exception as e:
                        self.td.data['address'] ='Bosnia and Herzegovina'      
                        self.logger.log(message='Error scraping address field.',category='ERROR', exception=e)  

                    try:
                        try:
                            tel_main = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'Kontakt osoba/Služba za kontakt')]])[1]")                          
                        except:
                            tel_main = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'/Служба за контакт')]])[1]")
                        # Scroll the element into view
                        self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", tel_main)
                        tel_main = tel_main.get_attribute('style').split(';')[1].replace(': ',':').strip()           
                        self.td.data['contact_person'] = WebDriverWait(self.driver, 10).until(EC.visibility_of_element_located((By.XPATH, f"(//div[contains(@style,'{tel_main}')])[2]"))).text.strip()
                        #print('contact_person',self.td.data['contact_person'])  #.text.strip()
                        self.logger.log(message='Successfully scraped contact_person field.',category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Not found contact_person fieldset to refer docs.',category='WARNING')   
                        
                    try:
                        try:
                            tel_main = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'Datum i vrijeme')]])[2]")
                        except:
                            tel_main = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'Датум и вријеме')]])[2]")
                        # Scroll the element into view
                        self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", tel_main)
                        tel_main = tel_main.get_attribute('style').split(';')[1].replace(': ',':').strip()           
                        closing_date = self.driver.find_element(By.XPATH, f"(//div[contains(@style,'{tel_main}')])[2]").text.strip()
                        self.td.data['closing_date'] = fn.format_date(closing_date, '%d.%m.%Y. %H:%M')
                        self.logger.log(message='Successfully scraped closing_date field.',category='DEBUG')
                    except Exception as e:
                        self.td.data['closing_date'] = fn.date_after_n_months(6,fn.get_dwt()) #Use only if mentioned in the document
                        self.logger.log(message='closing_date field not found set it to after 6 month date.',category='WARNING') 
                        
                  
                    try:
                        try:
                            estimated_cost1 = self.driver.find_element(By.XPATH, "(//div[span[contains(text(),'Procijenjena ukupna')]])[1]/following-sibling::div[1]").text.strip().replace(',','.').strip()
                        except:
                            estimated_cost1 = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'Процијењена укупна вриједност уговора')]])[1]/following-sibling::div[1]").text.strip().replace(',','.').strip()
                        #print('estimated_cost1',estimated_cost1)
                        try:
                            try:
                                estimated_cost2 = self.driver.find_element(By.XPATH, "(//div[span[contains(text(),'Procijenjena ukupna')]])[1]/following-sibling::div[2]").text.strip().replace(',','.').strip()
                            except:
                                estimated_cost2 = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'Процијењена укупна вриједност уговора')]])[1]/following-sibling::div[2]").text.strip().replace(',','.').strip()    
                            estimated_cost2 = int(estimated_cost2)
                            #print('estimated_cost2',estimated_cost2)
                            self.td.data['estimated_cost'] = str(estimated_cost2) + str(estimated_cost1) + 'BAM'
                        except:
                            self.td.data['estimated_cost'] = str(estimated_cost1)+ 'BAM'
                        
                        #print('estimated_cost',self.td.data['estimated_cost'])  #.text.strip()
                        self.logger.log(message='Successfully scraped emestimated_cost field.',category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='estimated_cost not found set it to refer docs.',category='WARNING')
  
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
                    EC.presence_of_element_located((By.XPATH, "./td[8]"))
                ).text.strip()
            #print('published_date',published_date)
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
                time.sleep(3)
            else:
                element = WebDriverWait(row, 10).until(EC.presence_of_element_located((By.XPATH, xpath)))
                self.driver.execute_script("arguments[0].click();", element)
                self.logger.log("Navigating to details page.", category='INFO')   
            self.goto_tab(1)  
            # Scroll to the bottom of the page
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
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
        self.td.data['country'] = "Bosnia and Herzegovina"
        self.td.data['regions'] = "Balkan, Southern Europe, Europe"
        self.td.data['funding_agency'] = "Self-Funded"

    #done
    def clean_data(self):
        # Cleaning data and additional formatting
        try:
            self.td.cleanup(filler='', translate_fields=['tender_title','description','authority_name','address','contact_person']) #'tender_title','description'
            time.sleep(2)
            self.td.cleanup(filler='', translate_fields=['tender_title','description','authority_name','address','contact_person']) #'tender_title','description'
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
            element = WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.XPATH, "//a[contains(text(),'Sljedeća')]")))
            self.driver.execute_script("arguments[0].click();", element)
            time.sleep(5)
            self.logger.log(f'Successfully move to page. {self.start_page}', category='INFO')
            self.start_page +=1
            return True
        except Exception as e:
            self.logger.log(message=f'Error move to page. {self.start_page}',
                                        category='CRITICAL', exception=e)
            return False
      

    #done
    def date_after_n_days(self, days, format_str="%d/%m/%Y"):
        return (datetime.now() - timedelta(days=days)).strftime(format_str)
        
class CA_Scraper:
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
        self.json_saver = output_json.DataSaver(self.script_name, fields=config.CA_FIELDS)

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
                self.driver = fn.init_chrome_driver(options_list=["user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/87.0.4280.88 Safari/537.36",'--headless'])#'--headless','--ignore-certificate-errors','--allow-running-insecure-content','--disable-web-security','--log-level=3' ## when script final make it headless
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
            
            #select language button
            element = WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.XPATH, "//li[@class='dropdown']")))
            self.driver.execute_script("arguments[0].click();", element)
            self.logger.log("click on change language button.", category='INFO')  

            element = WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.XPATH, "//a[normalize-space()='English']")))
            self.driver.execute_script("arguments[0].click();", element)
            self.logger.log("click on change English language.", category='INFO')   

            try:
                element = WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.XPATH, "//button[normalize-space()='Da']")))
                self.driver.execute_script("arguments[0].click();", element)
                self.logger.log("click on popup button.", category='INFO')   
                time.sleep(5)
                fn.load_page(self.driver, url=self.url)
                time.sleep(5)
            except:
                pass
            
            element = WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.XPATH, "//a[@id='advancedSearch']")))
            self.driver.execute_script("arguments[0].click();", element)
            self.logger.log("click on advanced Search.", category='INFO')   
            
            element = WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.XPATH, '//select[@ng-model="announcement.type"]')))
            # Wrap the element with Select class
            select = Select(element)
            # Select the option by value
            select.select_by_value("string:AwardNotice")  # "Award notice" option
            self.logger.log("select Award notice", category='INFO')   

            

            apply_button = WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.XPATH,"//a[span[normalize-space()='Search']]" )))
            self.driver.execute_script("arguments[0].click();", apply_button) 
            self.logger.log(message="click on apply button",category="INFO")

            time.sleep(2)
            self.logger.log(message=f"search setup done successfully.",
                                category='INFO')

        except Exception as e:
            self.logger.log(message="Advance search faild",
                            category='ERROR', exception=e)
        #page_count_setup
        self.select_page_count()
    
    #done
    def select_page_count(self):
        '''impliment this on serch setup'''
        try:
            page_option = WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.XPATH, "//select[@class='ng-pristine ng-untouched ng-valid ng-not-empty']")))
            self.driver.execute_script("arguments[0].click();", page_option)  
            select = Select(page_option)  #Select object from the dropdown element
            select.select_by_value("number:20") # Select the option with value '50'
            self.logger.log(message="pange count update to 20 successfully.")
        except Exception as e:
            self.logger.log(message="Error updateing page par data limit",
                            category='ERROR', exception=e)
   
    #done
    def parse_table(self):
        MAX_RETRIES = 2
        row_index = 0
        retries = MAX_RETRIES
        time.sleep(3)
        table_rows = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_all_elements_located((By.XPATH, "//table[@class='table table-striped table-condensed table-hover']/tbody/tr"))
        )

        # Parsing through all rows in the current page
        while row_index < len(table_rows):
            if self.golbal_break == True:
                self.logger.log(message='Fatched Data within the Published Date',
                            category='INFO')
                return
            try:
                # Initializing tender object
                self.td = bigclass.ContractAwards(WEB_URL_NAME)
                self.td.data['awards_published_date'] = fn.get_dwt()
                self.set_static_values()

                date_in_range = False
                
                '''change the below code to based on main page and the details page data available'''
                date_in_range = self.parse_date(row=table_rows[row_index])
                if date_in_range:

                    try:
                        self.td.data['org_name'] = WebDriverWait(table_rows[row_index], timeout=10).until(EC.presence_of_element_located((By.XPATH, "./td[6]"))).text.strip()
                        self.logger.log(message='Successfully scraped org_name field.',category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping org_name field.',category='ERROR', exception=e)

                    try:
                        self.td.data['title'] = self.td.data['description'] = table_rows[row_index].find_element(By.XPATH, "./td[5]").text.strip()
                        self.logger.log(message='Successfully scraped title, description fields.',category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping title, description fields.',category='ERROR', exception=e) 

                    try:
                        self.td.data['tender_notice_no'] =  self.td.data['uid'] = table_rows[row_index].find_element(By.XPATH, "./td[3]").text.strip()
                        self.logger.log(message='Successfully scraped tender_no field.',category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping tender_no field.',category='ERROR', exception=e)    

                    element1 = WebDriverWait(table_rows[row_index], 10).until(EC.presence_of_element_located((By.XPATH, "./td[9]//button")))
                    self.driver.execute_script("arguments[0].click();", element1)
                    element2 = WebDriverWait(table_rows[row_index], 10).until(EC.presence_of_element_located((By.XPATH, ".//a[@ng-click='view(row.id)']")))
                    self.driver.execute_script("arguments[0].click();", element2)
                    element3 = WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.XPATH, "//iframe[@class='announcement-placeholder']"))).get_attribute('src')
                    self.td.data['documents'] = url = element3
                    details_page = self.tander_details_page(url=url)


                    try:
                        try:
                            tel_main = WebDriverWait(self.driver, 10).until(EC.visibility_of_element_located((By.XPATH, "(//div[span[contains(normalize-space(),'Telefon')]])[2]")))
                        except:
                            tel_main = WebDriverWait(self.driver, 10).until(EC.visibility_of_element_located((By.XPATH, "(//div[span[contains(normalize-space(),'Телефон')]])[2]"))) 
                        # Scroll the element into view
                        self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", tel_main)
                        tel_main = tel_main.get_attribute('style').split(';')[1].replace(': ',':').strip()           
                        self.td.data['telephone_no'] = WebDriverWait(self.driver, 10).until(EC.visibility_of_element_located((By.XPATH, f"(//div[contains(@style,'{tel_main}')])[2]"))).text.strip()
                        #print('telephone_no',self.td.data['telephone_no'])  #.text.strip()
                        self.logger.log(message='Successfully scraped telephone_no field.',category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping telephone_no field.',category='ERROR', exception=e)   
                        
                    try:
                        try:
                            tel_main = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'Faks')]])[2]")
                        except:
                            tel_main = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'Факс')]])[2]")                         
                        # Scroll the element into view
                        self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", tel_main)
                        tel_main = tel_main.get_attribute('style').split(';')[1].replace(': ',':').strip()           
                        self.td.data['fax_number'] = self.driver.find_element(By.XPATH, f"(//div[contains(@style,'{tel_main}')])[2]").text.strip()
                        #print('fax_number',self.td.data['fax_number'])  #.text.strip()
                        self.logger.log(message='Successfully scraped fax_number field.',category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping fax_number field.',category='ERROR', exception=e)   
                        
                        
                    try:
                        try:
                            tel_main = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'Elektronska pošta')]])[1]")
                        except:
                            tel_main = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'Електронска пошта')]])[1]")
                        # Scroll the element into view
                        self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", tel_main)
                        tel_main = tel_main.get_attribute('style').split(';')[1].replace(': ',':').strip()           
                        self.td.data['email'] = self.driver.find_element(By.XPATH, f"(//div[contains(@style,'{tel_main}')])[2]").text.strip()
                        #print('email',self.td.data['email'])  #.text.strip()
                        self.logger.log(message='Successfully scraped email field.',category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping email field.',category='ERROR', exception=e)   
                        
                        
                    try:
                        try:
                            address = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'Adresa')]])[2]")
                            postal_code = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'Poštanski broj')]])[1]")
                            city = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'Općina/Grad')]])[1]")

                        except:
                            address = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'Адреса')]])[2]")
                            postal_code = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'Поштански број')]])[1]")
                            city = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'Опћина/Град')]])[1]")                           
                        
                        # Scroll the element into view
                        self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", address)
                        address = address.get_attribute('style').split(';')[1].replace(': ',':').strip()   
                        postal_code = postal_code.get_attribute('style').split(';')[1].replace(': ',':').strip()   
                        city = city.get_attribute('style').split(';')[1].replace(': ',':').strip()   

                        address = self.driver.find_element(By.XPATH, f"(//div[contains(@style,'{address}')])[2]").text.strip()
                        postal_code = self.driver.find_element(By.XPATH, f"(//div[contains(@style,'{postal_code}')])[2]").text.strip()
                        city = self.driver.find_element(By.XPATH, f"(//div[contains(@style,'{city}')])[2]").text.strip()
                        full_address =  address + postal_code + city
                        self.td.data['org_address'] = full_address + ' Bosnia and Herzegovina'      
                        
                        #print('org_address',self.td.data['org_address'])  #.text.strip()
                        self.logger.log(message='Successfully scraped org_address field.',category='DEBUG')
                    except Exception as e:
                        self.td.data['org_address'] ='Bosnia and Herzegovina'      
                        self.logger.log(message='Error scraping org_address field.',category='ERROR', exception=e)  

                    try:
                        try:
                            tel_main = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'/Служба за контакт')]])[1]")
                        except:
                            tel_main = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'Kontakt osoba')]])[1]")
                        # Scroll the element into view
                        self.driver.execute_script("arguments[0].scrollIntoView({behavior: 'smooth', block: 'center'});", tel_main)
                        tel_main = tel_main.get_attribute('style').split(';')[1].replace(': ',':').strip()           
                        self.td.data['contact_person'] = self.driver.find_element(By.XPATH, f"(//div[contains(@style,'{tel_main}')])[2]").text.strip()
                        #print('contact_person',self.td.data['contact_person'])  #.text.strip()
                        self.logger.log(message='Successfully scraped contact_person field.',category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Not found contact_person fieldset to refer docs.',category='WARNING')   

                  
                    try:
                        try:
                            estimated_cost1 = self.driver.find_element(By.XPATH, "(//div[span[contains(text(),'Procijenjena ukupna')]])[1]/following-sibling::div[1]").text.strip().replace(',','.').strip()                           
                        except:
                            estimated_cost1 = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'Процијењена укупна вриједност уговора')]])[1]/following-sibling::div[1]").text.strip().replace(',','.').strip()
                        #print('estimated_cost1',estimated_cost1)
                        try:
                            try:
                                estimated_cost2 = self.driver.find_element(By.XPATH, "(//div[span[contains(text(),'Procijenjena ukupna')]])[1]/following-sibling::div[2]").text.strip().replace(',','.').strip()
                                
                            except:
                                estimated_cost2 = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'Процијењена укупна вриједност уговора')]])[1]/following-sibling::div[2]").text.strip().replace(',','.').strip()
                            estimated_cost2 = int(estimated_cost2)
                            #print('estimated_cost2',estimated_cost2)
                            estimated_cost_final = str(estimated_cost2) + str(estimated_cost1) + 'BAM'
                        except:
                            estimated_cost_final = str(estimated_cost1)+ 'BAM'
                        #print('estimated_cost',estimated_cost_final)  #.text.strip()
                        # self.logger.log(message='Successfully scraped emestimated_cost field.',category='DEBUG')
                    except Exception as e:
                        pass
                        # self.logger.log(message='estimated_cost not found set it to refer docs.',category='WARNING')


                    try:
                        try:
                            tel_main = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'Naziv')]])[4]/following-sibling::div[3]").text.strip()
                        except:
                            tel_main = self.driver.find_element(By.XPATH, "(//div[span[contains(normalize-space(),'Naziv')]])[3]/following-sibling::div[4]").text.strip()                            
                        if estimated_cost_final:
                            self.td.data['contractor_details'] = tel_main + ', '+ estimated_cost_final
                        else:
                            self.td.data['contractor_details'] = tel_main
                        #print('contractor_details',self.td.data['contractor_details'])  #.text.strip()
                        self.logger.log(message='Successfully scraped contractor_details field.',category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Not found contractor_details fieldset to refer docs.',category='WARNING')  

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
                    EC.presence_of_element_located((By.XPATH, "./td[8]"))
                ).text.strip()
            #print('published_date',published_date)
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

            self.td.data['original_awards_publish_date'] = published_date
            self.logger.log(message='Successfully scraped original_awards_publish_date field.',
                            category='DEBUG')
            return True
        except:
            self.logger.log(message='Could not scrape original_awards_publish_date field.',
                            category='WARNING')
            return False
     

    #done   
    def tander_details_page(self,xpath=None,row=None,url=None,retries=2):
        try:
            if url:
                # Open the link in a new tab using JavaScript when href link found
                self.driver.execute_script(f"window.open('{url}', '_blank');")
                time.sleep(3)
            else:
                element = WebDriverWait(row, 10).until(EC.presence_of_element_located((By.XPATH, xpath)))
                self.driver.execute_script("arguments[0].click();", element)
                self.logger.log("Navigating to details page.", category='INFO')   
            self.goto_tab(1)  
            # Scroll to the bottom of the page
            self.driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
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
        self.td.data['project_location'] = "Bosnia and Herzegovina"
        self.td.data['regions'] = "Balkan, Southern Europe, Europe"
        self.td.data['funding_agency'] = "Self-Funded"

    #done
    def clean_data(self):
        # Cleaning data and additional formatting
        try:
            self.td.cleanup(filler='', translate_fields=['title','description','org_name','org_address','contact_person']) #'tender_title','description'
            time.sleep(2)
            self.td.cleanup(filler='', translate_fields=['title','description','org_name','org_address','contact_person']) #'tender_title','description'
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
            element = WebDriverWait(self.driver, 10).until(EC.presence_of_element_located((By.XPATH, "//a[contains(text(),'Sljedeća')]")))
            self.driver.execute_script("arguments[0].click();", element)
            time.sleep(5)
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
        
        logger = logs.Logging('CA_'+WEB_URL_NAME)
        CA_Scraper(url=URL,web_url_name=WEB_URL_NAME,script_name="CA_" + WEB_URL_NAME,existing_date_format=EXISTING_DATE_FORMAT
                ,start_days_ago=START_DAYS_AGO,end_days_ago=END_DAYS_AGO,start_page=START_PAGE)
    except Exception as e:
        logger.log(message="Error while running script.",
                   category='ERROR', exception=e)