import time
import warnings
import logging
import html
import json
import csv
import os
import pandas as pd

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.wait import WebDriverWait
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.keys import Keys
from datetime import date, datetime, timedelta
from bidsinfoglobal import bigclass, functions as fn, output_json, logs, config

# URLs Configuration
TANDER_URL = "https://eprocure.gov.in/cppp/latestactivetendersnew/cpppdata"
GLOBAL_TENDERS_URL = "https://eprocure.gov.in/cppp/globaltenders/cpppdata"
GLOBAL_TENDERS_STATE_URL = "https://eprocure.gov.in/cppp/globaltenders/mmpdata"
HIGHVALUE_TENDERS_URL = "https://eprocure.gov.in/cppp/highvaluetenders/cpppdata"
HIGHVALUE_TENDERS_STATE_URL = "https://eprocure.gov.in/cppp/highvaluetenders/mmpdata"

WEB_URL_NAME = "CentralCppp"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = "%d-%b-%Y %I:%M %p"
START_DAYS_AGO = 1
END_DAYS_AGO = 0

scrape_complete = False
scrape_retries = 1
date_matched_retry = 100000
global_break = False

logger = logs.Logging(SCRIPT_NAME)


class Scraper:
    def __init__(self):
        self.total_scraped = 0
        self.pages_parsed = 0
        self.logger = logger
        self.current_data_type = "tenders"
        self.threshold = date.today() - timedelta(START_DAYS_AGO)

        # Ignoring all warnings from modules
        warnings.filterwarnings("ignore", category=FutureWarning)
        logging.basicConfig(level=logging.ERROR)

        self.logger.log(f"Starting data fetching for Central CPPP.", category='INFO')
        self.json_saver = output_json.DataSaver(SCRIPT_NAME, fields=config.TD_FIELDS)

        # Main execution flow - scrape all tender types
        self.scrape_regular_tenders()
        self.scrape_global_tenders()
        self.scrape_highvalue_tenders()

        # Save any unsaved data to json
        self.json_saver.save_to_json()
        self.logger.log(f"All data stored as JSON. TOTAL SCRAPED {self.total_scraped} documents.", category='INFO')

    def scrape_regular_tenders(self):
        """Scrape regular tender data"""
        self.current_data_type = "regular_tenders"
        self.logger.log(f"Starting {self.current_data_type} data fetching.", category='INFO')
        self.fatch_data(fatch_url=TANDER_URL, state_find=0)
        self.logger.log(f"Complete fetched and uploaded into json file of TANDER data", category='INFO')
        self.logger.log(message=f"<-------------------->\n\n\n\n", category='INFO')
        time.sleep(2)

    def scrape_global_tenders(self):
        """Scrape global tender data (both central and state)"""
        # Global tenders central
        self.current_data_type = "global_tenders_central"
        self.logger.log(f"Starting {self.current_data_type} data fetching.", category='INFO')
        self.fatch_data(fatch_url=GLOBAL_TENDERS_URL, state_find=0)
        self.logger.log(f"Complete fetched and uploaded into json file of GLOBAL_TENDER data", category='INFO')
        self.logger.log(message=f"<-------------------->\n\n\n\n", category='INFO')

        # Global tenders state
        self.fatch_data(fatch_url=GLOBAL_TENDERS_STATE_URL, state_find=1)
        self.logger.log(f"Complete fetched and uploaded into json file of GLOBAL_STATE_TENDER data", category='INFO')
        self.logger.log(message=f"<-------------------->\n\n\n\n", category='INFO')
        time.sleep(2)

    def scrape_highvalue_tenders(self):
        """Scrape high value tender data (both central and state)"""
        # High value tenders central
        self.current_data_type = "highvalue_tenders_central"
        self.logger.log(f"Starting {self.current_data_type} data fetching.", category='INFO')
        self.fatch_data(fatch_url=HIGHVALUE_TENDERS_URL, state_find=0)
        self.logger.log(f"Complete fetched and uploaded into json file of HIGHVALUE_TENDER data", category='INFO')
        self.logger.log(message=f"<-------------------->\n\n\n\n", category='INFO')

        # High value tenders state
        self.fatch_data(fatch_url=HIGHVALUE_TENDERS_STATE_URL, state_find=1)
        self.logger.log(f"Complete fetched and uploaded into json file of HIGHVALUE_STATE_TENDER data", category='INFO')
        self.logger.log(message=f"<-------------------->\n\n\n\n", category='INFO')
        time.sleep(2)

    def fatch_data(self, fatch_url, state_find=0):
        """Fetch data from pages - exactly like original fatch_data function"""
        try:
            # driver setup
            driver = fn.init_chrome_driver(options_list=['--headless','--ignore-certificate-errors'])
            driver.maximize_window()
            fn.load_page(driver=driver, url=fatch_url, attempts=5)
        except Exception as e:
            self.logger.log(message=f"url load fail, error: {str(e)}", category='ERROR')
            raise ValueError("URL not fetched")

        # when threshold_matched=True stop fetching data
        threshold_matched = False
        page_count = 1  # change the page number in case script fail and start with diff page no
        
        try:
            while not threshold_matched:
                all_links = WebDriverWait(driver, 10).until(
                    EC.presence_of_all_elements_located((By.XPATH, "//table[@id='table']/tbody//tr"))
                )
            
                # process each link and fetch data
                for link in all_links:
                    # time.sleep(1)  # reduce scraping rate
                    page_url = link.find_element(By.XPATH, "./td[5]/a")
                    # Ctrl + Click (or Command + Click on Mac) to open the link in a new tab
                    ActionChains(driver).key_down(Keys.CONTROL).click(page_url).key_up(Keys.CONTROL).perform()

                    try:
                        if state_find == 1:
                            state = link.find_element(By.XPATH, "./td[6]").text
                        else:
                            state = None
                    except:
                        state = None

                    try:
                        title = link.find_element(By.XPATH, "./td[5]").text
                    except:
                        title = None

                    # Switch to the new tab
                    driver.switch_to.window(driver.window_handles[1])
                    driver.implicitly_wait(5)

                    # captcha - exactly like original
                    if state_find == 0:
                        try:
                            if WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.XPATH, "//img[@title='Image CAPTCHA']"))):
                                captcha_text = WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.XPATH, "//img[@title='Image CAPTCHA']"))).get_attribute('alt')  # captcha text
                                input_captcha = driver.find_element(By.XPATH, "//input[@id='edit-captcha-response']").send_keys(captcha_text)
                                submit = driver.find_element(By.XPATH, "//input[@id='edit-save']").click()
                                time.sleep(2)  # Wait for page to load after captcha
                        except:
                            # No captcha found or error handling captcha
                            pass

                    # Get tender data
                    self.get_tanders_data(driver, state=state, tender_title=title)
                    
                    if (self.tander.data['original_published_date'] is not None and 
                        datetime.strptime(self.tander.data['original_published_date'], '%Y/%m/%d %H:%M:%S').date() < self.threshold):
                        print("date is smaller")
                        print("lesser date found", self.threshold, 'apd is', self.tander.data['original_published_date'])
                        self.logger.log(message=f"Time delta match", category='INFO')
                        self.logger.log(message=f"Tender data fetching complete", category='INFO')
                        # close new tab
                        driver.close()
                        # Switch back to the original tab
                        driver.switch_to.window(driver.window_handles[0])
                        threshold_matched = True
                        break
                    else:
                        # Store the data
                        self.json_saver.update(self.tander.data)
                        self.total_scraped += 1
                        # close new tab
                        driver.close()
                        # Switch back to the original tab
                        driver.switch_to.window(driver.window_handles[0])
                
                if threshold_matched:
                    break
                    
                # next page process
                try:
                    next_page = driver.find_element(By.XPATH, "//div[@align='right']//a[@class='paginate_button'][normalize-space()='Next »']")
                    if next_page:
                        next_page.click()
                        self.logger.log(message=f"Page:{page_count} data fetching complete", category='INFO')
                        page_count += 1
                        time.sleep(2)
                    else:
                        threshold_matched = True
                        # close the driver
                        driver.close()
                except:
                    threshold_matched = True
                    # close the driver
                    driver.quit()

        except Exception as e:
            print(f"error : {e}")
            self.logger.log(message=f"An error occurred: {e}", category='ERROR')
        finally:
            try:
                driver.quit()
            except:
                pass

    def get_tanders_data(self, driver, state=None, tender_title=None):
        """Fetch related tender data - exactly like original get_tanders_data function"""
        time.sleep(0.5)
        print("start fetching inside data")
        
        self.tander = bigclass.Tenders(web_url_name=WEB_URL_NAME)
        self.tander.data['original_published_date'] = datetime.now().strftime('%Y/%m/%d %H:%M:%S')
        
        try:
            self.tander.data['original_published_date'] = driver.find_element(By.XPATH, "//td[normalize-space()='ePublished Date']/following-sibling::td[2]").text
            self.tander.data['original_published_date'] = fn.format_date(date_str=self.tander.data['original_published_date'], fmt_from=EXISTING_DATE_FORMAT)
        except:
            self.logger.log(message=f"original_published_date not found in Date:{self.tander.data['original_published_date']}, Tender No.: {self.tander.data.get('tender_no', 'Unknown')}")
            self.tander.data['original_published_date'] = None
        
        try:
            self.tander.data['tender_no'] = driver.find_element(By.XPATH, "//td[normalize-space()='Tender Reference Number']/following-sibling::td[2]").text
        except:
            self.logger.log(message=f"tender_no not found in Date:{self.tander.data['original_published_date']}, Tender No.: {self.tander.data.get('tender_no', 'Unknown')}")
            self.tander.data['tender_no'] = None
        
        try:
            address = driver.find_element(By.XPATH, "//td[normalize-space()='Address']/ancestor::tr/td[3]/div").text
            location = driver.find_element(By.XPATH, "//td[normalize-space()='Location']/following-sibling::td[2]").text
            if state:
                self.tander.data['address'] = address + ', ' + location + ', ' + state
            else:
                self.tander.data['address'] = address + ', ' + location
        except:
            self.logger.log(message=f"address not found in Date:{self.tander.data['original_published_date']}, Tender No.: {self.tander.data.get('tender_no', 'Unknown')}")
            self.tander.data['address'] = None

        try:
            self.tander.data['authority_name'] = driver.find_element(By.XPATH, "//td[normalize-space()='Organisation Name']/ancestor::tr/td[3]/div").text
        except:
            self.logger.log(message=f"authority_name not found in Date:{self.tander.data['original_published_date']}, Tender No.: {self.tander.data.get('tender_no', 'Unknown')}")
            self.tander.data['authority_name'] = None

        self.tander.data['telephone'] = "Refer Documents"
        self.tander.data['fax_number'] = "Refer Documents"
        self.tander.data['email'] = "Refer Documents"

        try:
            self.tander.data['contact_person'] = driver.find_element(By.XPATH, "//td[normalize-space()='Name']/ancestor::tr/td[3]/div").text
        except:
            self.logger.log(message=f"contact_person not found in Date:{self.tander.data['original_published_date']}, Tender No.: {self.tander.data.get('tender_no', 'Unknown')}")
            self.tander.data['contact_person'] = None

        try:
            self.tander.data['description'] = driver.find_element(By.XPATH, "//td[normalize-space()='Work Description']/following-sibling::td[2]/div").text
        except:
            self.logger.log(message=f"description not found in Date:{self.tander.data['original_published_date']}, Tender No.: {self.tander.data.get('tender_no', 'Unknown')}")
            self.tander.data['description'] = None

        try:
            self.tander.data['tender_title'] = tender_title
        except:
            self.logger.log(message=f"tender_title not found in Date:{self.tander.data['original_published_date']}, Tender No.: {self.tander.data.get('tender_no', 'Unknown')}")
            self.tander.data['tender_title'] = None
        
        self.tander.data['tender_type'] = 'Live'
        self.tander.data['country'] = 'India'
        self.tander.data['regions'] = 'South Asia, Asia'
        self.tander.data['tender_competition'] = 'Not-Specified'

        try:
            emd = driver.find_element(By.XPATH, "//td[contains(normalize-space(),'EMD')]/following-sibling::td[2]").text
            self.tander.data['emd'] = fn.normalize_inr(self.tander.data['emd'] )
            self.tander.data['emd'] = int(emd.replace('₹', '').strip())
        except:
            self.logger.log(message=f"emd not found in Date:{self.tander.data['original_published_date']}, Tender No.: {self.tander.data.get('tender_no', 'Unknown')}")
            self.tander.data['emd'] = None
        
        self.tander.data['estimated_cost'] = "Refer Documents"

        try:
            self.tander.data['documents'] = driver.find_element(By.XPATH, "//td[normalize-space()='Tender Document']/following-sibling::td[2]//a").get_attribute("href")
        except:
            self.logger.log(message=f"documents not found in Date:{self.tander.data['original_published_date']}, Tender No.: {self.tander.data.get('tender_no', 'Unknown')}")
            self.tander.data['documents'] = None

        try:
            self.tander.data['closing_date'] = driver.find_element(By.XPATH, "//td[normalize-space()='Bid Submission End Date']/following-sibling::td[2]").text
            self.tander.data['closing_date'] = fn.format_date(date_str=self.tander.data['closing_date'], fmt_from=EXISTING_DATE_FORMAT)
        except:
            self.logger.log(message=f"closing_date not found in Date:{self.tander.data['original_published_date']}, Tender No.: {self.tander.data.get('tender_no', 'Unknown')}")
            self.tander.data['closing_date'] = None

        try:
            self.tander.data['uid'] = driver.find_element(By.XPATH, "//td[normalize-space()='Tender Reference Number']/following-sibling::td[2]").text
        except:
            self.logger.log(message=f"uid not found in Date:{self.tander.data['original_published_date']}, Tender No.: {self.tander.data.get('tender_no', 'Unknown')}")
            self.tander.data['uid'] = None

        self.tander.cleanup()
        self.logger.log(message=f"Data fetched Date:{self.tander.data['original_published_date']}, Tender No.: {self.tander.data['tender_no']}", category='INFO')


if __name__ == '__main__':
    try:
        Scraper()
    except Exception as e:
        logger.log(message="Error while running script.", category='ERROR', exception=e)