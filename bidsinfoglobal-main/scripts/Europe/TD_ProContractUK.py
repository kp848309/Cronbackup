from bidsinfoglobal.bigclass import *
import logging
from selenium import webdriver
from selenium.webdriver.common.by import By
import time
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import os
import json
from datetime import datetime, timedelta
from deep_translator import GoogleTranslator
import re
import codecs
from bidsinfoglobal.output_json import DataSaver
from bidsinfoglobal import functions as fn
from selenium.webdriver.chrome.options import Options
from bidsinfoglobal.logs import Logging
from selenium.common.exceptions import NoSuchElementException


logger = Logging("TD_ProContractUK")

chrome_options = Options()
chrome_options.add_argument("--headless") 
driver = webdriver.Chrome(options=chrome_options)
url = "https://procontract.due-north.com/Opportunities/Index?Page=1&PageSize=10&SortColumn=ExpressionStartDate&SortDirection=Descending&ResultFilterHistoryId=00000000-0000-0000-0000-000000000000&tabName=opportunities"
driver.get(url)  
time.sleep(1)

acpt = driver.find_element(By.XPATH, '/html/body/div[6]/div/div[1]/input[2]')
time.sleep(1)
acpt.click()

def get_scrape_range(days_back):
    end_date_limit = datetime.now()
    start_date_limit = end_date_limit - timedelta(days=days_back)
    return start_date_limit, end_date_limit

# put range hare 
start_date, end_date = get_scrape_range(1)
start_date_str = start_date.strftime("%d/%m/%Y %H:%M:%S")
end_date_str = end_date.strftime("%d/%m/%Y %H:%M:%S")
split_result = start_date_str.split(" ")
split_result1 = end_date_str.split(" ")
start_date_only = split_result[0]
end_date_only = split_result1[0]
logger.log(f"Scraping from {start_date_only} to {end_date_only}")
start_dt = datetime.strptime(start_date_only, "%d/%m/%Y")
end_dt = datetime.strptime(end_date_only, "%d/%m/%Y")
data_procontract=[]

def clean_text(text):
    try:  
        cleaned_text = codecs.decode(text, 'unicode_escape')
        return cleaned_text.encode('latin1').decode('utf-8')
    except Exception:
     
        return text

json_saver = DataSaver("TD_ProContractUK", chunk_size=50)

try:
    pagination_element = driver.find_element(By.XPATH, '//div[@class="pagination pull-left"]//span[@class="pagination-item current"]//a')
    total_pages = int(pagination_element.text)  
    logger.log(f"Total pages found: {total_pages}")

except Exception as e:
    logger.log(f"Could not find total pages, defaulting to 1. Exception: {e}")
    total_pages = 1  

    
for j in range(91):
    table = driver.find_element(By.XPATH, '/html/body/div[1]/main/form/div[4]/div/div/div/div/div[2]/table/tbody')
    rows = table.find_elements(By.XPATH, './/tr')
    logger.log(f"Page {j + 1} - Found {len(rows)} rows.")
    
    for i in range(len(rows)):
        expression_start1 = rows[i].find_element(By.XPATH, './td[3]').text
        logger.log(f"Expression Start Date: {expression_start1}")
        expression_start = datetime.strptime(expression_start1, "%d/%m/%Y")

        if start_dt <= expression_start <= end_dt:

            try:
                title = rows[i].find_element(By.XPATH, './td[1]').text
                logger.log(f"Title: {title}")
            except Exception as e:
                logger.log("Exception in title: {}".format(type(e).__name__))
                title = "Refer data"
            try:
                buyer = rows[i].find_element(By.XPATH, './td[2]').text
                logger.log(f"Buyer: {buyer}")
            except Exception as e:
                logger.log("Exception in buyer: {}".format(type(e).__name__))
                buyer = "Refer Documents"
            try:
                expression_end = rows[i].find_element(By.XPATH, './td[4]').text
                logger.log(expression_end)
            except Exception as e:
                logger.log("Exception in expression_end: {}".format(type(e).__name__))
                expression_end_date = datetime.strptime(expression_start1, "%d/%m/%Y") + timedelta(days=180) 
                expression_end = expression_end_date.strftime("%d/%m/%Y")
                logger.log(f"Expression end date not available, setting to 6 months after start: {expression_end}")
            try:
                estimated_value = rows[i].find_element(By.XPATH, './td[5]').text = rows[i].find_element(By.XPATH, './td[1]').text
                logger.log(estimated_value)
            except Exception as e:
                logger.log("Exception in estimated_value: {}".format(type(e).__name__))
                estimated_value = "Refer Documents"
           
            link = rows[i].find_element(By.XPATH, './td/a')  
            url = link.get_attribute('href')
            link.click() 
            WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.XPATH, '/html/body/div[1]/main/div/div[1]/div[1]/div')))
            new_url = driver.current_url
    
            table2 = driver.find_element(By.XPATH, '/html/body/div[1]/main/div/div[1]/div[1]/div')
            
            try:
                Opportunity_Id = table2.find_element(By.XPATH, './div[1]//div[@class="cell400"]').text
                logger.log(Opportunity_Id )
            except Exception as e:
                Opportunity_Id = table2.find_element(By.XPATH, './div[1]//div[@class="cell400"]').text
                logger.log("Exception in  : {}".format(type(e).__name__))
                Opportunity_Id = "Refer Documents"
                
            try:
                Title = table2.find_element(By.XPATH, './div[2]//div[@class="cell400"]').text
                logger.log(Title)
            except Exception as e:
                logger.log("Exception in Title: {}".format(type(e).__name__))
                Title = "Refer Documents"
                
            try:
                Categories = table2.find_element(By.XPATH, './div[3]//div[@class="cell400"]').text
                logger.log(Categories)
            except Exception as e:
                logger.log("Exception in Categories: {}".format(type(e).__name__))
                Categories = "Refer Documents"

            try:
                Description = table2.find_element(By.XPATH, './div[4]//div[@class="cell400 description show-more--fade js-readmore-fade show-all"]').text
                logger.log(Description)
            except Exception as e:
                try:
                    Description = table2.find_element(By.XPATH, './div[4]//div[@class="cell400 description show-more--fade js-readmore-fade"]').text
                    logger.log(Description)
                except Exception as e2:
                    Description = "Refer Documents"
                    logger.log("Description not available, set to: Refer Documents")

            try:
                Region = table2.find_element(By.XPATH, './div[5]//div[@class="cell400"]').text
                logger.log(Region)
            except Exception as e:
                logger.log("Exception in Region: {}".format(type(e).__name__))
                Region = "Refer Documents"
          
            try:
                Estimated_value = table2.find_element(By.XPATH, './div[6]//div[@class="cell400"]').text
                logger.log(estimated_value)
            except Exception as e:
                logger.log("Exception in estimated_value : {}".format(type(e).__name__))
                Estimated_value = "Refer Documents"
                
            try:
                Keywords = table2.find_element(By.XPATH, './div[7]//div[@class="cell400"]').text
                logger.log(Keywords)
            except Exception as e:
                logger.log("Exception in Keywords: {}".format(type(e).__name__))
                Keywords = "Refer Documents"

          
            time.sleep(1)
            table3 = driver.find_element(By.XPATH, '/html/body/div[1]/main/div/div[2]/div[2]')
           
            try:
                Contact = table3.find_element(By.XPATH, './div[2]//div[@class="cell"]').text
                logger.log(Contact)
            except Exception as e:
                logger.log("Exception in Contact : {}".format(type(e).__name__))
                Contact = "Refer Documents"
            try:
                Email = table3.find_element(By.XPATH, './div[3]//div[@class="cell"]').text
                logger.log(Email)
            except Exception as e:
                logger.log("Exception in Email : {}".format(type(e).__name__))
                Email = "Refer Documents"
            try:
                telephone = table3.find_element(By.XPATH, './div[4]//div[@class="cell"]').text
                logger.log(telephone)
            except Exception as e:
                logger.log("Exception in telephone: {}".format(type(e).__name__))
                telephone = "Refer Documents"
            try:
                Address = table3.find_element(By.XPATH, './div[5]//div[@class="cell"]').text
                logger.log(Address)
            except Exception as e:
                logger.log("Exception in Address : {}".format(type(e).__name__))
                Address = "Refer Documents"


            date_expression_start = datetime.strptime(expression_start1, "%d/%m/%Y")
            formatted_date_expression_start = date_expression_start.strftime("%Y/%m/%d")
           
            date_expression_end = datetime.strptime(expression_end, "%d/%m/%Y")
            formatted_date_expression_end = date_expression_end.strftime("%Y/%m/%d")
       
            des_text = clean_text(Description)
            cleaned_des = des_text.replace('\n', ' ') 
            Title_text = clean_text(Title)
            cleaned_address = Address.replace('\n', ' ') 
            Estimated_value_text = clean_text(Estimated_value)
            Categories_text = clean_text(Categories)
            Categories_text_number = Categories_text.split(" ")[0]
            c_date = datetime.now().date()
            current_date = c_date.strftime("%Y/%m/%d")
        
            row_data = {
                "script_name":"TD_ProContractUK",
                "authority_name": buyer,
                "address":cleaned_address,
                "telephone": telephone,
                "fax_number": "Refer Documents",
                "email":Email ,
                "contact_person":Contact ,
                "big_ref_no": " ",
                "tender_title":Title_text ,
                "description": cleaned_des,
                "tender_type": "Live",
                "tender_no": Opportunity_Id,
                "tender_competition": "Not-Specified",
                "original_published_date": formatted_date_expression_start,
                "closing_date": formatted_date_expression_end,
                "country": "United Kingdom",
                "emd": "Refer Documents",
                "estimated_cost": Estimated_value_text,
                "documents":new_url,
                "sectors": " ",
                "regions": "Europe, Northern Europe",
                "cpv_codes":Categories_text_number,
                "funding_agency": "Self-Funded",
                "published_date":current_date,
                "uid": Opportunity_Id,
            }

            json_saver.update(row_data)
            time.sleep(1)
            driver.back()
            WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.XPATH, '/html/body/div[1]/main/form/div[4]/div/div/div/div/div[2]/table/tbody')))
            table = driver.find_element(By.XPATH, '/html/body/div[1]/main/form/div[4]/div/div/div/div/div[2]/table/tbody')
            rows = table.find_elements(By.XPATH, './/tr')
          

        elif expression_start < start_dt:
            logger.log(f"Breaking at date: {expression_start}", category="INFO")
            break
            
    try:
        
        next_page = driver.find_element(By.XPATH, '//div[@id="divGrid"]//div[@style="overflow: hidden;"]//div[@class="pagination pull-left"]//span[@class="pagination-item next"]//a[@class="pager"]')
        
       
        next_page.click()
    except NoSuchElementException:
        print("No more pages available. Exiting.")
        break

json_saver.save_to_json()


logger.log("Scraping complete. Data saved.", category="INFO")
driver.quit()



















