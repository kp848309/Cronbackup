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


URL = "https://www.etenders.gov.mt/epps/viewCFTSFromFTSAction.do#Captcha"
WEB_URL_NAME = "etenders_mt"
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
        self.phase = False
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

            status = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.XPATH, "//select[@id='Status']"))
            )
            # Create Select object from the dropdown element
            select = Select(status)
            
            # Select the option with value '50'
            select.select_by_visible_text('Tender Submission')
            self.logger.log(message=f"add value Tender Submission in status",category="INFO")

            

            # select_date_criatearea = WebDriverWait(self.driver, timeout=10).until(
            #     EC.presence_of_element_located((By.XPATH, "//select[@id='dtBidClosingselect1']"))
            # )
            # select_date_criatearea.click()
            # select_tpd = select_date_criatearea.find_element(By.XPATH, "//option[@value='110']").click()
            # self.logger.log(message="select date criate area",category="INFO")


            start_date = WebDriverWait(self.driver, timeout=3).until(
                EC.presence_of_element_located((By.XPATH, "//input[@id='TenderPublicationFromDateLbl']"))
            )
            time.sleep(2)
            # Remove readonly attribute using JavaScript if necessary
            self.driver.execute_script("arguments[0].removeAttribute('readonly')", start_date)

            # Set the date value (format: DD/MM/YYYY)
            start_date.send_keys(self.date_after_n_days(START_DAYS_AGO,"%d/%m/%Y"))

            # Alternative: Use JavaScript to directly set the value
            self.driver.execute_script("arguments[0].value = '24/02/2025';", start_date)

            # Optional: Simulate pressing Enter if required
            start_date.send_keys(Keys.RETURN)
            self.logger.log(message="click on start_date button and add start_date",category="INFO")


            end_date = WebDriverWait(self.driver, timeout=3).until(
                EC.presence_of_element_located((By.XPATH, "//input[@id='TenderPublicationUntilDateLbl']"))
            ) #.send_keys(self.date_after_n_days(END_DAYS_AGO,'%d/%m/%Y'))
            time.sleep(2)
            # Remove readonly attribute using JavaScript if necessary
            self.driver.execute_script("arguments[0].removeAttribute('readonly')", end_date)

            # Set the date value (format: DD/MM/YYYY)
            end_date.send_keys(self.date_after_n_days(END_DAYS_AGO,'%d/%m/%Y'))

            # Alternative: Use JavaScript to directly set the value
            self.driver.execute_script("arguments[0].value = '24/02/2025';", end_date)

            # Optional: Simulate pressing Enter if required
            end_date.send_keys(Keys.RETURN)
            self.logger.log(message="click on end_date button and add end_date",category="INFO")
            
            #solve captcha if find
            captcha=False
            while not captcha:
                captcha = self.captcha_solve()

            time.sleep(2)
            self.logger.log(message=f"search setup done successfully.",
                                category='INFO')
            

        except Exception as e:
            self.logger.log(message="Advance search faild",
                            category='ERROR', exception=e)
        #page_count_setup
        self.select_page_count()


    def captcha_solve(self):
        try:
            from PIL import Image
            import pytesseract as pt
            from IPython.display import Image, display
            import tempfile 

            pt.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

          

            captcha_element = self.driver.find_element(By.ID, "CAPTCHA")
            captcha_element.click()
            captcha_image = captcha_element.screenshot_as_png

            # Save the screenshot to a temporary file
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as temp_file:
                temp_path = temp_file.name
                temp_file.write(captcha_image)

            # Display the image and extract text using pytesseract
            # display(Image(filename=temp_path))
            solved_captcha= pt.image_to_string(temp_path)
            print(solved_captcha)
            send_ceptcha = self.driver.find_element(By.ID,"Captcha")
            send_ceptcha.clear()
            send_ceptcha.send_keys(solved_captcha)

            apply_button = WebDriverWait(self.driver, timeout=3).until(
                EC.presence_of_element_located((By.XPATH, "//input[@title='Search']"))
            ).click()
            self.logger.log(message="click on apply button",category="INFO")


            try:
                try_again = WebDriverWait(self.driver, timeout=10).until(
                    EC.presence_of_element_located((By.XPATH, "//li[contains(., 'mismatch, please try again')]"))
                )
                self.logger.log(message=f"Captcha not Solved.",
                category='INFO')
                return False
            except:
                self.logger.log(message=f"Captcha Solved successfully.",
                                category='INFO')
                return True

        except Exception as e:
            self.logger.log(message='Error scraping captcha field.',
                            category='ERROR', exception=e)
            return False


    def select_page_count(self):
        '''impliment this on serch setup'''
        try:
            page_option = WebDriverWait(self.driver, timeout=8).until(
                EC.presence_of_element_located((By.XPATH, "//select[@id='T01_pss']"))
            )
            # page_option.click()
            # WebDriverWait(page_option, timeout=8).until(
            #     EC.presence_of_element_located((By.XPATH, "xpath"))
            # ).click()
            # self.logger.log(message="Update page par data limit to 100",
            #                 category='INFO')
            # Create Select object from the dropdown element
            select = Select(page_option)
            
            # Select the option with value '50'
            select.select_by_value("100")
            time.sleep(5)
            self.logger.log(message=f"pange count update to 100 successfully.",
                category='INFO')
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
            table_rows = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_all_elements_located((By.XPATH, "//table[@id='T01']/tbody/tr"))
            )
        except:
            self.logger.log(message="Table data isn't loading. or not found.",
                            category='INFO')
            if self.phase == True:
                golbal_break = True
            return 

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
                try:
                    tender_title = WebDriverWait(table_rows[row_index], timeout=10).until(EC.presence_of_element_located((By.XPATH, "./td[2]/a")))
                    self.td.data['tender_title'] = tender_title.text.strip()
                    self.logger.log(message='Successfully scraped tender_title field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping tender_title field.',
                                    category='ERROR', exception=e)
                    
                try:
                    closing_date = table_rows[row_index].find_element(By.XPATH, "./td[6]").text.strip()
                    self.td.data['closing_date'] = fn.format_date(closing_date, "%d/%m/%Y %H:%M:%S")
                    self.logger.log(message='Successfully scraped closing_date field.',
                                    category='DEBUG')
                except Exception as e:
                    self.td.data['closing_date'] = fn.date_after_n_months(6,fn.get_dwt()) #Use only if mentioned in the document
                    self.logger.log(message='Error scraping closing_date field.',
                                category='ERROR', exception=e)          
                # time.sleep(1) # reduce scraping rate
                # Collecting fields that are available in table and #move to details page

                # incase data in first page table use table_rows[row_index] instend of self.driver
                self.td.data['documents'] = url = tender_title.get_attribute('href')
                details_page = self.tander_details_page(url=url)

                '''change the below code to based on main page and the details page data available'''

                date_in_range = self.parse_date()
                if date_in_range:
                    try:
                        authority_name = WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "//dt[normalize-space()='Name of Contracting Authority:']/following-sibling::dd[1]/a")))
                        self.td.data['authority_name'] = authority_name.text.strip()
                        self.logger.log(message='Successfully scraped authority_name field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping authority_name field.',
                                        category='ERROR', exception=e)
                    
                    try:
                        self.td.data['description'] = self.driver.find_element(By.XPATH, "//dt[normalize-space()='Description:']/following-sibling::dd[1]").text.strip()
                        self.logger.log(message='Successfully scraped description field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping description field.',
                                        category='ERROR', exception=e)        

                    try:
                        self.td.data['tender_no'] =  self.driver.find_element(By.XPATH, "//dt[normalize-space()='CfT CA Unique ID:']/following-sibling::dd[1]").text.strip()
                        self.logger.log(message='Successfully scraped tender_no field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping tender_no field.',
                                        category='ERROR', exception=e)    


                    try:
                        estimated_cost= self.driver.find_element(By.XPATH, "//dt[normalize-space()='Estimated Contract Value (EUR):']/following-sibling::dd[1]").text.strip().replace(',','') + 'EUR'
                        if estimated_cost != 'EUR' or estimated_cost != '0EUR' or estimated_cost != '-EUR':
                            self.td.data['estimated_cost'] = estimated_cost
                        else:
                            self.td.data['estimated_cost'] = 'Refer Documents'
                        self.logger.log(message='Successfully scraped emestimated_cost field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping estimated_cost field.',
                                        category='ERROR', exception=e)
                    
                                                                
                    try:
                        self.td.data['cpv_codes'] = self.driver.find_element(By.XPATH,"//dt[normalize-space()='CPV Codes:']/following-sibling::dd[1]").text.strip()
                        self.logger.log(message='Successfully scraped cpv_codes field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping cpv_codes field.',
                                        category='ERROR', exception=e)

                    self.driver.execute_script(f"window.open('{authority_name.get_attribute('href')}', '_blank');")
                    self.goto_tab(2)


                    try:
                        address =  WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "//dt[normalize-space()='Address:']/following-sibling::dd[1]"))).text.strip()
                        pcode =  WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "//dt[normalize-space()='Postal Code:']/following-sibling::dd[1]"))).text.strip()
                        city =  WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "//dt[normalize-space()='City:']/following-sibling::dd[1]"))).text.strip()
                        country =  WebDriverWait(self.driver, timeout=10).until(EC.presence_of_element_located((By.XPATH, "//dt[normalize-space()='Country:']/following-sibling::dd[1]"))).text.strip()
                        self.td.data['address'] = f"{address}, {pcode}, {city}, {country}"  # if add anything add here + str
                        self.logger.log(message='Successfully scraped address field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping address field.',
                                        category='ERROR', exception=e)
                        
                    try:
                        self.td.data['telephone'] = self.driver.find_element(By.XPATH, "//dt[normalize-space()='Phone Number:']/following-sibling::dd[1]").text.strip()
                        self.logger.log(message='Successfully scraped telephone field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping telephone field.',
                                        category='ERROR', exception=e)   
                        
                                           
                    try:
                        email = self.driver.find_element(By.XPATH, "//dt[normalize-space()='Email:']/following-sibling::dd[1]").text.strip()
                        if email and fn.is_valid_email(email):
                            self.td.data['email'] = email
                        else:
                            self.td.data['email'] = 'Refer Documents'
                        self.logger.log(message='Successfully scraped email field.',
                                        category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Error scraping email field.',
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
        global START_PAGE
        try:
            try:
                next_page_button = WebDriverWait(self.driver, timeout=5).until(
                    EC.presence_of_element_located((By.XPATH, "(//button[@id='nextNav' and @disabled='disabled'])[1]"))
                )
                if not self.phase:
                    status = WebDriverWait(self.driver, timeout=10).until(
                    EC.presence_of_element_located((By.XPATH, "//select[@id='Status']"))
                    )
                    # Create Select object from the dropdown element
                    select = Select(status)
                    
                    # Select the option with value '50'
                    select.select_by_visible_text('Proposal Submission(PMC)')
                    self.logger.log(message=f"add value Proposal Submission(PMC) in status",category="INFO")

                    apply_button = WebDriverWait(self.driver, timeout=3).until(
                        EC.presence_of_element_located((By.XPATH, "//input[@title='Search']"))
                    ).click()
                    self.logger.log(message="click on apply button",category="INFO")
                    self.phase = True
                    return True
                return False
            except:
                next_page_button = WebDriverWait(self.driver, timeout=5).until(
                    EC.presence_of_element_located((By.XPATH, "(//button[@id='nextNav' and @disabled='disabled'])[1]"))
                )
                self.driver.execute_script("arguments[0].click();", next_page_button)
                START_PAGE +=1
                self.logger.log(message=f'Successfully move to page. {START_PAGE}',
                                            category='DEBUG')
                return True
            
        except Exception as e:
            self.logger.log(message=f'Error move to page. {START_PAGE}',
                                        category='CRITICAL', exception=e)
            return False
        
    def parse_date(self,row=None):
        global date_matched_retry, golbal_break
        try:
            published_date = WebDriverWait(self.driver, timeout=15).until(
                    EC.presence_of_element_located((By.XPATH, "//dt[normalize-space()='Date of Publication/Invitation:']/following-sibling::dd[1]"))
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
            # tander_details_link = WebDriverWait(row, timeout=5).until(
            #                 EC.presence_of_element_located((By.XPATH, "xpath"))
            #             ).click()
            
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
        self.td.data['contact_person'] = "Refer Documents"
        self.td.data['country'] = "Malta"
        self.td.data['regions'] = "Mediterranean, Southern Europe, Europe"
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
    



if __name__ == '__main__':
    try:
        Scraper()
    except Exception as e:
        logger.log(message="Error while running script.",
                   category='ERROR', exception=e)