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
import csv
import os
import pandas as pd
import re
from dateutil.relativedelta import relativedelta


#set your timedelta
delta_count =  1 # time delta count

#basic
threshold = date.today() - timedelta(delta_count)

TANDER_URL = "https://tender.nprocure.com/"
AWARD_URL = None

SCRIPT_NAME = "NprocureGJ_IN" 

tander_json_file = f'{config.TMP_DIR}/TD_{SCRIPT_NAME}-{fn.get_dwt('%Y-%m-%d-%H-%M-%S')}.json'
tander_csv_file = f'TD_{SCRIPT_NAME}-{fn.get_dwt('%Y-%m-%d-%H-%M-%S')}.csv'
# award_json_file = f'{config.TMP_DIR}/CA_{SCRIPT_NAME}-{fn.get_dwt('%Y-%m-%d-%H-%M-%S')}.json'


#log
logs = Logging(script_name=SCRIPT_NAME)

try:
    #driver setup
    driver = fn.init_chrome_driver(options_list=['--ignore-certificate-errors','--ignore-ssl-errors']) #,'--headless'
    driver.maximize_window()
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

def is_valid_email(email):
    # Regular expression for validating an email
    email_regex = r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$'
    
    # Match the email with the regex
    if re.match(email_regex, email):
        return True
    else:
        return False

def get_tanders_data(driver,estimated_cost):
    """Fatch releated tander data"""
    time.sleep(0.5)
    global tander
    tander = Tenders(web_url_name = SCRIPT_NAME)
    tander.data['published_date'] = datetime.now().strftime('%Y/%m/%d %H:%M:%S')
    tander.data['estimated_cost'] = estimated_cost
        
    try:
        tander.data['tender_no'] = driver.find_element(By.XPATH, "//td[normalize-space()='IFB/Tender Notice No']/following-sibling::td").text.strip()
    except:
        logs.log(message=f"tender_no not found  in Date:{tander.data['original_published_date']}, Tender No.: {tander.data['tender_no']}")
        tander.data['tender_no'] = None
    
    try:
        tander.data['original_published_date'] = driver.find_element(By.XPATH, "//td[normalize-space()='Bid Submission Start Date']/following-sibling::td").text.strip()
        tander.data['original_published_date'] = fn.format_date(date_str=tander.data['original_published_date'],fmt_from="%d-%m-%Y %H:%M")
    except:
        logs.log(message=f"original_published_date not found  in Date:{tander.data['original_published_date']}, Tender No.: {tander.data['tender_no']}")
        tander.data['original_published_date'] = None

    try:
        tander.data['authority_name'] = driver.find_element(By.XPATH, "//td[normalize-space()='Organization Name']/following-sibling::td").text.strip()
    except:
        logs.log(message=f"authority_name not found  in Date:{tander.data['original_published_date']}, Tender No.: {tander.data['tender_no']}")

    try:
        address= driver.find_element(By.XPATH, "//td[normalize-space()='Address']/following-sibling::td").text.strip()
        tander.data['address'] = address + " Gujarat, India"
    except:
        logs.log(message=f"address not found  in Date:{tander.data['original_published_date']}, Tender No.: {tander.data['tender_no']}")


    try:
        telephone_email = driver.find_element(By.XPATH, "//td[normalize-space()='Contact Details']/following-sibling::td").text.strip() 
        if ',' in  telephone_email:
            both = telephone_email.split(',')
            if is_valid_email(both[0]):
                tander.data['email'] = both[0]
                tander.data['telephone'] = both[1]
            else:
                tander.data['email'] = both[1]
                tander.data['telephone'] = both[0]

        elif is_valid_email(telephone_email):
            tander.data['email'] = telephone_email
        else:
            tander.data['telephone'] = telephone_email
    except:
        logs.log(message=f"telephone not found  in Date:{tander.data['original_published_date']}, Tender No.: {tander.data['tender_no']}")
        tander.data['telephone'] = None
        tander.data['email'] = None

    # tander.data['fax_number'] = "Refer Documents"
    # try:
    #     tander.data['email'] = driver.find_element(By.XPATH, "//td[normalize-space()='Contact Details']/following-sibling::td").text.strip() 
    # except:
    #     logs.log(message=f"email not found  in Date:{tander.data['original_published_date']}, Tender No.: {tander.data['tender_no']}")
    #     tander.data['email'] = None

    try:
        tander.data['contact_person'] = driver.find_element(By.XPATH, "//td[normalize-space()='Officer Inviting Bids']/following-sibling::td").text.strip()
    except:
        logs.log(message=f"contact_person not found  in Date:{tander.data['original_published_date']}, Tender No.: {tander.data['tender_no']}")
        tander.data['contact_person'] = None
    
    try:
        tander.data['tender_title'] = driver.find_element(By.XPATH, "//td[normalize-space()='Tender title/Name Of Project']/following-sibling::td").text.strip()
    except:
        logs.log(message=f"tender_title not found  in Date:{tander.data['original_published_date']}, Tender No.: {tander.data['tender_no']}")
        tander.data['tender_title'] = None
    

    try:
        tander.data['description'] = driver.find_element(By.XPATH, "//td[normalize-space()='Description of Material/Name of Work']/following-sibling::td").text.strip()
    except:
        logs.log(message=f"description not found  in Date:{tander.data['original_published_date']}, Tender No.: {tander.data['tender_no']}")
        tander.data['description'] = None


    tander.data['tender_type'] = 'Live'
    tander.data['tender_competition'] = 'Not-Specified'
    tander.data['country'] = 'India'
    tander.data['regions'] = 'South Asia, Asia'
    
    

    try:
        tander.data['closing_date'] = driver.find_element(By.XPATH, "//td[normalize-space()='Bid Submission Closing Date']/following-sibling::td").text.strip()
        tander.data['closing_date'] = fn.format_date(date_str=tander.data['closing_date'],fmt_from="%d-%m-%Y %H:%M")
    except:
        logs.log(message=f"closing_date not found  in Date:{tander.data['original_published_date']}, Tender No.: {tander.data['tender_no']}")
        six_months_later = datetime.today() + relativedelta(months=6)
        formatted_six_months_later = six_months_later.strftime("%d-%m-%Y %H:%M")
        tander.data['closing_date'] = fn.format_date(date_str=formatted_six_months_later,fmt_from="%d-%m-%Y %H:%M")

    try:
        emd = driver.find_element(By.XPATH, "//td[normalize-space()='Bid Security/EMD/Proposal Security INR ( OFFLINE)']/following-sibling::td").text.strip()
        tander.data['emd'] = int(emd.split("INR.")[0].replace(",",'').strip())
    except:
        logs.log(message=f"emd not found  in Date:{tander.data['original_published_date']}, Tender No.: {tander.data['tender_no']}")
        tander.data['emd'] = "Refer Documents"
    

    try:
        tander.data['documents'] = [element.get_attribute("href") for element in  driver.find_elements(By.XPATH, "//a[contains(normalize-space(),'.pdf')]")]
    except:
        logs.log(message=f"documents not found  in Date:{tander.data['original_published_date']}, Tender No.: {tander.data['tender_no']}")
        tander.data['documents'] = None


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


    tander.cleanup() #translate_fields=['authority_name','address','description','tender_title',]
    logs.log(message=f"Data Fatched Date:{tander.data['original_published_date']}, Tender No.: {tander.data['tender_no']}", category='INFO')



# when threshold_matched=True stop fatching data
threshold_matched = False 
page_count = 1
try:
    file_exists = os.path.isfile(tander_csv_file)
    with open(tander_csv_file, mode='a', newline='', encoding='utf-8') as file:
        # Prepare to write to the CSV file using DictWriter
        writer = None
        while not threshold_matched:
            time.sleep(1)
            all_links = WebDriverWait(driver, 10).until(EC.presence_of_all_elements_located((By.XPATH,  "//table[@id='DataTables_Table_0']/tbody/tr")))
            #process each link and fatch data
            for link in all_links:
                # time.sleep(2)  # reduce scraping rate
                page_url = link.find_element(By.XPATH, ".//a[contains(normalize-space(),'Tender Id :')]")#.get_attribute('href')
                time.sleep(0.5)
                try:
                    estimated_cost = link.find_element(By.XPATH, "./p[contains(normalize-space(),'Estimated Contract Value :')]").text.strip().split(':')[1].strip()
                except:
                    estimated_cost = "Refer Documents"

                # Ctrl + Click (or Command + Click on Mac) to open the link in a new tab
                # Create ActionChains object
                # action = ActionChains(driver)

                # Hold down Control (Command for Mac), then click the element
                # action.key_down(Keys.CONTROL).click(page_url).key_up(Keys.CONTROL).perform()
                try:
                    page_url.click()
                except Exception as e:
                    logs.log(message=f"Link not clickable Error: {e}", category='INFO')
                # Get the count of active browser windows or tabs
    
                # Open a new tab using JavaScript
                # driver.execute_script("window.open('');")
                # Switch to the new tab
                driver.switch_to.window(driver.window_handles[1])
                driver.implicitly_wait(5)
                # fn.load_page_by_locator(driver=driver,url=page_url,locator= (By.XPATH, "//span[normalize-space()='The procuring entity']/ancestor::div/span[@class='text']"))
                get_tanders_data(driver,estimated_cost=estimated_cost)
                if  tander.data['original_published_date'] is not None and datetime.strptime(tander.data['original_published_date'], '%Y/%m/%d %H:%M:%S').date() < threshold:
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
            try:
                next_page = WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.XPATH,  "//li[@class='paginate_button page-item next']/a[contains(text(),'Next')]")))
                # driver.find_element(By.XPATH, "//li[@class='paginate_button page-item next']/a[contains(text(),'Next')]")
                next_page.click()
                logs.log(message=f"Page:{page_count} data  Fatching complete", category='INFO')
                page_count +=1
                time.sleep(2)
            except:
                logs.log(message=f"Last Page:{page_count} found data Fatching complete", category='INFO')
                threshold_matched = True
                #close the driver
                driver.close()
            
except Exception as e:
    print(f"error : {e}")
    logs.log(message=f"An error occurred: {e}", category='ERROR')


csv_to_json_process(csv_file_path=tander_csv_file,json_file_path=tander_json_file)
logs.log(message=f"complate Fatched and uploaded into josn file of Tender data", category='INFO')

while logs.log_queue:
    time.sleep(0.1)  # Check every 100 milliseconds if the log queue is empty