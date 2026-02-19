from bidsinfoglobal import functions as fn
from bidsinfoglobal import config
from bidsinfoglobal.logs import Logging
from bidsinfoglobal.bigclass import Tenders, ContractAwards
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.wait import WebDriverWait
import time
import html
import json
from datetime import date, datetime, timedelta
from selenium.webdriver import ActionChains
from selenium.webdriver.common.keys import Keys
import re
import csv
import os
import pandas as pd

#set your timedelta
delta_count =  1 # time delta count

#basic
threshold = date.today() - timedelta(delta_count)

TANDER_URL = "https://sppp.rajasthan.gov.in/bidlist.php"
AWARD_URL = None

SCRIPT_NAME = "RJCppp" 

tander_json_file = f"{config.TMP_DIR}/TD_{SCRIPT_NAME}-{fn.get_dwt('%Y-%m-%d-%H-%M-%S')}.json"
tander_csv_file = f"TD_{SCRIPT_NAME}-{fn.get_dwt('%Y-%m-%d-%H-%M-%S')}.csv"
# TANDER_DATA = []
# award_json_file = f'{config.TMP_DIR}/CA_{SCRIPT_NAME}-{fn.get_dwt('%Y-%m-%d-%H-%M-%S')}.json'
# AWARD_DATA = []


#log
logs = Logging(script_name=SCRIPT_NAME)

custom_user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/58.0.3029.110 Safari/537.3"

try:
    #driver setup
    driver = fn.init_chrome_driver(options_list=["--disable-blink-features=AutomationControlled",'--ignore-certificate-errors','--ignore-ssl-errors',f"user-agent={custom_user_agent}",
                                                 "--disable-gpu","--no-sandbox","--disable-dev-shm-usage","--window-size=1920,1080"]) #,'--headless'
    driver.maximize_window()
    driver.execute_cdp_cmd(
        "Page.addScriptToEvaluateOnNewDocument",
        {"source": """
            Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
        """}
    )

    fn.load_page(driver=driver, url=TANDER_URL,attempts=5)
except Exception as e:
    logs.log(message=f"url load fail, error: {str(e)}", category='ERROR')
    ValueError("URL not fatched")

#csv file convert to json file after process done
def csv_to_json_process(csv_file_path, json_file_path):
    """add csv file data in to given path of json file, after process remove csv file"""
    try:
        df = pd.read_csv(csv_file_path)

        # Convert the DataFrame to JSON
        json_data = df.to_json(orient='records', lines=False)

        # Replace escaped slashes
        json_data = json_data.replace(r'\/', '/')

        # Load the JSON string into a Python object
        json_object = json.loads(json_data)

        # Write the corrected JSON to a file with indentation
        with open(json_file_path, 'w') as json_file:
            json.dump(json_object, json_file, indent=4)
        
        time.sleep(2)
        if os.path.isfile(csv_file_path):
            try:
                os.remove(csv_file_path)
                logs.log(message=f"CSV File '{csv_file_path}' deleted successfully.", category='INFO')
            except Exception as e:
                print(f"Error deleting the file: {e}")
                logs.log(message=f"Error deleting the file: {e}", category='ERROR')
            

    except Exception as e:
        logs.log(message=f"An error occurred while processing CSV to JSON: {e}", category="INFO")


# -------------------- Tander's data fatching ------------------------#
logs.log(message=f"Start Fatching The Tenders Data", category='INFO')
tander = None
award = None

def contains_hindi(text):
    """find s if the text contains hindi characters"""

    # Use a regex pattern for Devanagari script
    hindi_pattern = re.compile(r'[\u0900-\u097F]+')
    return bool(hindi_pattern.search(text))

def get_tanders_data(driver):
    """Fatch releated tander data"""
    # time.sleep(0.5)
    global tander
    tander = Tenders(web_url_name = SCRIPT_NAME)
    tander.data['original_published_date'] = datetime.now().strftime('%Y/%m/%d %H:%M:%S')
    try:
        tander.data['authority_name'] = driver.find_element(By.XPATH, "//td[normalize-space()='Department Name']/following-sibling::td[1]").text
    except:
        logs.log(message=f"authority_name not found  in Date:{tander.data['original_published_date']}, Tender No.: {tander.data['tender_no']}")
        tander.data['authority_name'] = None

    try:
        address = driver.find_element(By.XPATH, "//td[normalize-space()='Office Address:']/following-sibling::td[1]").text
        tander.data['address'] = address + ', Rajasthan, India'
    except:
        logs.log(message=f"address not found  in Date:{tander.data['original_published_date']}, Tender No.: {tander.data['tender_no']}")
        tander.data['address'] = None

    # try:
    #     tander.data['telephone'] = None
    # except:
    #     logs.log(message=f"telephone not found  in Date:{tander.data['original_published_date']}, Tender No.: {tander.data['tender_no']}")
    #     tander.data['telephone'] = None

    try:
        email_mobile = driver.find_element(By.XPATH, "//td[normalize-space()='Procuring Entity Contact:']/following-sibling::td[1]").text
        # Replace "[at]" with "@" and "[dot]" with "." in the email
        cleaned_string = email_mobile.replace("[at]", "@").replace("[dot]", ".")

        # Extract email using regex
        email = re.search(r'[\w\.-]+@[\w\.-]+', cleaned_string).group()

        # Extract mobile number using regex (assuming it's 10 digits)
        mobile = re.search(r'\b\d{10}\b', cleaned_string).group()
        tander.data['email'] = email
        tander.data['telephone'] = mobile

    except:
        logs.log(message=f"email_mobile not found  in Date:{tander.data['original_published_date']}, Tender No.: {tander.data['tender_no']}")
        tander.data['email'] = None
        tander.data['telephone'] = None

    try:
        tander.data['contact_person'] = driver.find_element(By.XPATH, "//td[normalize-space()='Procuring Entity Name:']/following-sibling::td[1]").text
        # print("contact_person", tander.data['contact_person'])
    except:
        logs.log(message=f"contact_person not found  in Date:{tander.data['original_published_date']}, Tender No.: {tander.data['tender_no']}")
        tander.data['contact_person'] = None
    
    try:
        tender_title = driver.find_element(By.XPATH, "//td[normalize-space()='Bid Title']/following-sibling::td[1]").text
        if contains_hindi(tender_title):
            tander.data['tender_title'] = driver.find_element(By.XPATH, "//td[normalize-space()='Bid Sub Type']/following-sibling::td[1]").text
        else:
            tander.data['tender_title'] = tender_title
    except:
        logs.log(message=f"tender_title not found  in Date:{tander.data['original_published_date']}, Tender No.: {tander.data['tender_no']}")
        tander.data['tender_title'] = None

    tander.data['description'] = tander.data['tender_title']

    # try:
    #     tander.data['description'] = driver.find_element(By.XPATH, "//td[normalize-space()='Product Category']/ancestor::tr/td[3]/div").text
    # except:
    #     logs.log(message=f"description not found  in Date:{tander.data['original_published_date']}, Tender No.: {tander.data['tender_no']}")
    #     tander.data['description'] = None
    # tander.data['tender_title'] = tander.data['contact_person']
    
    try:
        tander.data['tender_no'] = driver.find_element(By.XPATH, "//td[contains(normalize-space(),'NIB Reference no')]/following-sibling::td[1]").text
        # print("tender_no", tander.data['tender_no'])
    except:
        logs.log(message=f"tender_no not found  in Date:{tander.data['original_published_date']}, Tender No.: {tander.data['tender_no']}")
        tander.data['tender_no'] = None


    tander.data['tender_type'] = 'Live'
    tander.data['country'] = 'India'
    tander.data['regions'] = 'South Asia, Asia'
    tander.data['tender_competition'] = 'Not-Specified'

    try:
        tander.data['original_published_date'] = driver.find_element(By.XPATH, "//td[contains(normalize-space(),'Bid Publish Date')]/following-sibling::td[1]").text.strip()
        tander.data['original_published_date'] = fn.format_date(date_str=tander.data['original_published_date'],fmt_from="%d/%m/%Y")
    except:
        logs.log(message=f"original_published_date not found  in Date:{tander.data['original_published_date']}, Tender No.: {tander.data['tender_no']}")
        tander.data['original_published_date'] = None

    try:
        tander.data['closing_date'] = driver.find_element(By.XPATH, "//td[contains(normalize-space(),'Bid Submission End Date')]/following-sibling::td[1]").text.strip()
        tander.data['closing_date'] = fn.format_date(date_str=tander.data['closing_date'],fmt_from="%d/%m/%Y")
    except:
        logs.log(message=f"closing_date not found  in Date:{tander.data['original_published_date']}, Tender No.: {tander.data['tender_no']}")
        tander.data['closing_date'] = None

    # try:
    #     emd = driver.find_element(By.XPATH, "//td[contains(normalize-space(),'EMD')]/following-sibling::td[2]").text
    #     tander.data['emd'] = int(emd.replace('₹', '').strip())
    # except:
    #     logs.log(message=f"emd not found  in Date:{tander.data['original_published_date']}, Tender No.: {tander.data['tender_no']}")
    #     tander.data['emd'] = None
    tander.data['emd']="Refer Documents"

    try:
        raw_value = driver.find_element(
            By.XPATH,
            "//td[contains(normalize-space(),'Bid Amount')]/following-sibling::td[1]"
        ).text.strip()

        if raw_value in ('', 'NA', '0', '0.00'):
            tander.data['estimated_cost'] = 'Refer Documents'
        else:
            # Remove currency symbols and commas before processing
            numeric_value = raw_value.replace('₹', '').replace(',', '').strip()
            tander.data['estimated_cost'] = f"INR {numeric_value}"

    except Exception:
        logs.log(
            message=f"estimated_cost not found in Date:{tander.data['original_published_date']}, "
                    f"Tender No.: {tander.data['tender_no']}"
        )
        tander.data['estimated_cost'] = 'Refer Documents'


    # try:
    #     tander.data['documents'] = driver.find_element(By.XPATH, "//td[contains(normalize-space(),'Bid Document')]/following-sibling::td[1]/a").get_attribute("href")
    # except:
    #     logs.log(message=f"documents not found  in Date:{tander.data['original_published_date']}, Tender No.: {tander.data['tender_no']}")
    #     tander.data['documents'] = None
    tander.data['documents'] = "Refer Documents"


    # try:
    #     estimated_cost = None
    #     tander.data['estimated_cost'] = float(estimated_cost.replace(',', '').strip())
    # except:
    #     logs.log(message=f"estimated_cost not found  in Date:{tander.data['original_published_date']}, Tender No.: {tander.data['tender_no']}")
    #     tander.data['estimated_cost'] = None

    try:
        tander.data['uid'] = tander.data['tender_no']
    except:
        logs.log(message=f"uid not found  in Date:{tander.data['original_published_date']}, Tender No.: {tander.data['tender_no']}")
        tander.data['uid'] = None

    logs.log(message=f"Tender No.: {tander.data['tender_no']} data Fatching complete", category='INFO')
    tander.cleanup() #translate_fields=['authority_name','address','description','tender_title',]
    # logs.log(message=f"complate Fatched Tender url: {page_url}", category='INFO')

time.sleep(5)
#letest data start from last page
correct_page = True
while correct_page:
    try:
        print("start try")
        check_correct_page = WebDriverWait(driver, 10).until(EC.presence_of_element_located ((By.XPATH,  "//table[@id='examplesearch']/tbody/tr")))
        correct_page = False
        print("end try")
    except:
        print("inside the except")
        click_letest = WebDriverWait(driver, 10).until(EC.presence_of_element_located ((By.XPATH,  "//a[@id='navbarDropdownMenuLinkLatest']"))).click()
        time.sleep(2)
        active_bid = WebDriverWait(driver, 10).until(EC.presence_of_element_located ((By.XPATH,  "//a[normalize-space()='Active Bid']"))).click()
        

def goto_tab(driver, n):
    driver.switch_to.window(driver.window_handles[n])

def clear_extra_tabs(driver):
    for tab in driver.window_handles[1:]:
        driver.switch_to.window(tab)
        driver.close()
        driver.switch_to.window(driver.window_handles[0])



print("page found")
time.sleep(2)
# when threshold_matched=True stop fatching data
threshold_matched = False 
page_count = 1
try:
    file_exists = os.path.isfile(tander_csv_file)
    with open(tander_csv_file, mode='a', newline='', encoding='utf-8') as file:
        # Prepare to write to the CSV file using DictWriter
        writer = None
        while not threshold_matched:
            driver.implicitly_wait(5)
            all_links = WebDriverWait(driver, 10).until(EC.presence_of_all_elements_located((By.XPATH,  "//table[@id='examplesearch']/tbody/tr")))
            #process each link and fatch data
            for link in all_links:
                time.sleep(1)  # reduce scraping rate
                # page_url = link.find_element(By.XPATH, "./td[8]/a").get_attribute('href')
                # page_url =  WebDriverWait(link, 10).until(EC.presence_of_element_located((By.XPATH,  "./td[8]/a")))
                try:
                    site_link = link.find_element(By.XPATH, "./td[8]/a").click()
                    driver.switch_to.window(driver.window_handles[1])
                    time.sleep(2)
                    # goto_tab(driver, 1)
                    # clear_extra_tabs(driver)
                    # site_link = link.find_element(By.XPATH, "./td[8]/a").click()
                    # driver.switch_to.window(driver.window_handles[2])
                    
                except:
                    continue
                # Switch to the new tab
                # fn.load_page_by_locator(driver=driver,url=page_url,locator= (By.XPATH, "//span[normalize-space()='The procuring entity']/ancestor::div/span[@class='text']"))
                get_tanders_data(driver)
                if  tander.data['original_published_date'] is not None and datetime.strptime(tander.data['original_published_date'], '%Y/%m/%d').date() < threshold:
                    print("date is samller")
                    print("lesser date found", threshold, 'apd is', tander.data['original_published_date'] )
                    logs.log(message=f"Time delta match", category='INFO')
                    logs.log(message=f"Tander data Fatching complete", category='INFO')
                    #close new teb
                    driver.close()
                    # Switch back to the original tab
                    driver.switch_to.window(driver.window_handles[0])
                    time.sleep(2)
                    threshold_matched = True
                    break
                else:
                    # TANDER_DATA.append(tander.data)
                    # Append data to CSV file
                    if writer is None:
                        headers = list(tander.data.keys())
                        writer = csv.DictWriter(file, fieldnames=headers)
                        if not file_exists:
                            writer.writeheader()

                    writer.writerow(tander.data)
                    #close new teb
                    driver.close()
                    # Switch back to the original tab
                    driver.switch_to.window(driver.window_handles[0])
            
            # next page process (here next_page menning it's go previos page)
            next_page = driver.find_element(By.XPATH, "//div[@id='examplesearch_paginate']/a[@class='paginate_button next']")
            
            if not next_page:
                threshold_matched = True
                #close the driver
                driver.close()
            else:
                next_page.click()
                logs.log(message=f"Page:{page_count} data  Fatching complete", category='INFO')
                page_count +=1
                time.sleep(2)

except Exception as e:
    print(f"error : {e}")
    logs.log(message=f"An error occurred: {e}", category='ERROR')
    

#save data into json file
csv_to_json_process(csv_file_path=tander_csv_file,json_file_path=tander_json_file)
logs.log(message=f"complate Fatched and uploaded into josn file of Tender data", category='INFO')

while logs.log_queue:
    time.sleep(0.1)  # Check every 100 milliseconds if the log queue is empty