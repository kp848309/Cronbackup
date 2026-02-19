from bidsinfoglobal import functions as fn
from bidsinfoglobal import config
from bidsinfoglobal.logs import Logging
from bidsinfoglobal.bigclass import Tenders
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.wait import WebDriverWait
from selenium.webdriver import ActionChains
from selenium.webdriver.common.keys import Keys
import time, json, csv, os, gc
import pandas as pd
from datetime import date, datetime, timedelta

# ---------------- CONFIG ---------------- #
delta_count = 1  # timedelta for threshold
threshold = date.today() - timedelta(delta_count)
TANDER_URL = "https://eprocure.gov.in/cppp/latestactivetendersnew/mmpdata"
CORRIGENDUMS_URL = "https://eprocure.gov.in/cppp/latestactivecorrigendumsnew/cpppdata"
SCRIPT_NAME = "StateCppp"

# <<<<<<< Updated upstream
WEB_URL_NAME = "StateCppp"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = "%d-%b-%Y %I:%M %p"
START_DAYS_AGO = 1
END_DAYS_AGO = 0
# =======
tander_json_file = f"{config.TMP_DIR}/TD_{SCRIPT_NAME}-{fn.get_dwt('%Y-%m-%d-%H-%M-%S')}.json"
tander_csv_file = f"TD_{SCRIPT_NAME}-{fn.get_dwt('%Y-%m-%d-%H-%M-%S')}.csv"
corrigendums_json_file = f"{config.TMP_DIR}/TD_{SCRIPT_NAME}_corrigendums-{fn.get_dwt('%Y-%m-%d-%H-%M-%S')}.json"
corrigendums_csv_file = f"TD_{SCRIPT_NAME}_corrigendums-{fn.get_dwt('%Y-%m-%d-%H-%M-%S')}.csv"
# >>>>>>> Stashed changes

logs = Logging(script_name=SCRIPT_NAME)

# ---------------- HELPER FUNCTIONS ---------------- #
def csv_to_json_process(csv_file_path, json_file_path):
    """Convert CSV file to JSON file and delete CSV."""
    try:
        df = pd.read_csv(csv_file_path)
        json_data = df.to_json(orient='records', lines=False).replace(r'\/', '/')
        json_object = json.loads(json_data)

        with open(json_file_path, 'w') as json_file:
            json.dump(json_object, json_file, indent=4)

        if os.path.isfile(csv_file_path):
            os.remove(csv_file_path)
            logs.log(message=f"CSV File '{csv_file_path}' deleted successfully.", category='INFO')

    except Exception as e:
        logs.log(message=f"An error occurred while processing CSV to JSON: {e}", category="ERROR")


# <<<<<<< Updated upstream
class Scraper:
    def __init__(self):
        self.total_scraped = 0
        self.pages_parsed = 0
        self.logger = logger
        self.current_data_type = "tenders"  # Track what we're scraping
# =======
def clear_extra_tabs(driver):
    """Close all extra tabs and keep only main tab."""
    for tab in driver.window_handles[1:]:
        driver.switch_to.window(tab)
        driver.close()
    driver.switch_to.window(driver.window_handles[0])
# >>>>>>> Stashed changes


# ---------------- MAIN DATA EXTRACTION ---------------- #
def get_tanders_data(driver, state=None, tender_title=None):
    """Extract single tender details."""
    tander = Tenders(web_url_name=SCRIPT_NAME)
    tander.data['published_date'] = datetime.now().strftime('%Y/%m/%d %H:%M:%S')

    def safe_xpath(xpath, default=None, attr=None):
        try:
# <<<<<<< Updated upstream
            # Setting up the chromedriver
            try:
                self.driver = fn.init_chrome_driver(options_list=['--ignore-certificate-errors','--ignore-ssl-errors'])
                self.driver.maximize_window()
                self.logger.log(message=f"Initialized chromedriver.", category='INFO')
            except Exception as e:
                scrape_retries -= 1
                self.logger.log(message="Chromedriver could not be initialized. TERMINATING SCRIPT.",
                                category='CRITICAL', exception=e)
                return
# =======
            el = driver.find_element(By.XPATH, xpath)
            return el.get_attribute(attr) if attr else el.text
        except:
            return default
# >>>>>>> Stashed changes

    try:
        tander.data['original_published_date'] = fn.format_date(
            date_str=safe_xpath("//td[normalize-space()='ePublished Date']/following-sibling::td[2]"),
            fmt_from="%d-%b-%Y %I:%M %p"
        )
    except:
        tander.data['original_published_date'] = None

    tander.data['tender_no'] = safe_xpath("//td[normalize-space()='Tender Reference Number']/following-sibling::td[2]")
    address = safe_xpath("//td[normalize-space()='Address']/ancestor::tr/td[3]/div")
    location = safe_xpath("//td[normalize-space()='Location']/following-sibling::td[2]")
    tander.data['address'] = f"{address}, {location}, {state}" if state else f"{address}, {location}"

    tander.data['authority_name'] = safe_xpath("//td[normalize-space()='Organisation Name']/ancestor::tr/td[3]/div")
    tander.data['contact_person'] = safe_xpath("//td[normalize-space()='Name']/ancestor::tr/td[3]/div")
    tander.data['description'] = safe_xpath("//td[normalize-space()='Work Description']/following-sibling::td[2]/div")
    tander.data['tender_title'] = tender_title
    tander.data['tender_type'] = 'Live'
    tander.data['country'] = 'India'
    tander.data['regions'] = 'South Asia, Asia'
    tander.data['tender_competition'] = 'Not-Specified'
    tander.data['telephone'] = tander.data['fax_number'] = tander.data['email'] = "Refer Documents"

    try:
        emd_text = safe_xpath("//td[contains(normalize-space(),'EMD')]/following-sibling::td[2]")
        if emd_text:
            tander.data['emd'] = int(emd_text.replace('₹', '').replace(',', '').strip())
        else:
            tander.data['emd'] = None
    except:
        tander.data['emd'] = None

    tander.data['estimated_cost'] = "Refer Documents"
    tander.data['documents'] = safe_xpath("//td[normalize-space()='Tender Document']/following-sibling::td[2]//a", attr="href")
    tander.data['closing_date'] = safe_xpath("//td[normalize-space()='Bid Submission End Date']/following-sibling::td[2]")

    if tander.data['closing_date']:
        tander.data['closing_date'] = fn.format_date(date_str=tander.data['closing_date'], fmt_from="%d-%b-%Y %I:%M %p")

    tander.data['uid'] = tander.data['tender_no']
    tander.cleanup()
    return tander.data


# ---------------- FETCHING FUNCTION ---------------- #
def fatch_data(fatch_url, csv_file_path, state_find=0, retries=3):
    """Main function to scrape all tenders with pre-check on date."""
    logs.log(message=f"Start fetching data from: {fatch_url}", category='INFO')

    MAX_RECORDS_PER_SESSION = 5000
    MAX_SKIP_LIMIT = 10000
    records_processed = 0
    skipped_count = 0
    page_count = 1
    threshold_matched = False

    driver = fn.init_chrome_driver(options_list=['headless','--ignore-certificate-errors', '--ignore-ssl-errors'])
    fn.load_page(driver=driver, url=fatch_url, attempts=5)

    headers_written = os.path.isfile(csv_file_path)
    headers = None

    while not threshold_matched and skipped_count < MAX_SKIP_LIMIT:
        try:
            all_links = WebDriverWait(driver, 10).until(
                EC.presence_of_all_elements_located((By.XPATH, "//table[@id='table']/tbody//tr"))
            )

            with open(csv_file_path, mode='a', newline='', encoding='utf-8') as file:
                writer = None

                for link in all_links:
                    if skipped_count >= MAX_SKIP_LIMIT:
                        logs.log(message=f"Reached skip limit ({MAX_SKIP_LIMIT}). Stopping script.", category='INFO')
                        threshold_matched = True
                        break

                    try:
                        # Get date directly from main list
                        date_text = link.find_element(By.XPATH, "./td[2]").text.strip()
                        try:
                            tender_date = datetime.strptime(date_text, "%d-%b-%Y %I:%M %p").date()
                        except:
                            tender_date = None

                        if tender_date != threshold:
                            skipped_count += 1
                            logs.log(message=f"Skipping tender (Main page date: {tender_date}) "
                                             f"— not matching threshold ({threshold}) | Total skipped: {skipped_count}",
                                     category='INFO')
                            continue  # skip without opening detail page

                        # Date matches → open detail page
                        page_url_element = link.find_element(By.XPATH, "./td[5]/a")
                        title = link.find_element(By.XPATH, "./td[5]").text
                        state = link.find_element(By.XPATH, "./td[6]").text if state_find == 1 else None

                        ActionChains(driver).key_down(Keys.CONTROL).click(page_url_element).key_up(Keys.CONTROL).perform()
                        driver.switch_to.window(driver.window_handles[1])

                        tender_data = get_tanders_data(driver, state=state, tender_title=title)

                        if not writer:
                            headers = list(tender_data.keys())
                            writer = csv.DictWriter(file, fieldnames=headers)
                            if not headers_written:
                                writer.writeheader()
                                headers_written = True

                        writer.writerow(tender_data)
                        file.flush()
                        records_processed += 1

                        driver.close()
                        driver.switch_to.window(driver.window_handles[0])
                        del tender_data
                        gc.collect()

                        if records_processed % MAX_RECORDS_PER_SESSION == 0:
                            logs.log(message="Restarting Chrome to free memory...", category='INFO')
                            driver.quit()
                            time.sleep(2)
                            driver = fn.init_chrome_driver(
                                options_list=['--ignore-certificate-errors', '--ignore-ssl-errors', '--headless']
                            )
                            fn.load_page(driver=driver, url=fatch_url)
                            break

                    except Exception as e:
                        logs.log(message=f"Error processing row: {e}", category='ERROR')
                        clear_extra_tabs(driver)
                        driver.switch_to.window(driver.window_handles[0])
                        continue

            # Next page
            if not threshold_matched and skipped_count < MAX_SKIP_LIMIT:
                try:
                    next_page = driver.find_element(By.XPATH, "//a[@class='paginate_button'][normalize-space()='Next »']")
                    if next_page.is_enabled():
                        next_page.click()
                        logs.log(message=f"Page {page_count} done (Processed: {records_processed}, Skipped: {skipped_count})", category='INFO')
                        page_count += 1
                        time.sleep(1)
                    else:
                        threshold_matched = True
                except:
                    threshold_matched = True

        except Exception as e:
            retries -= 1
            logs.log(message=f"Page fetch error: {e}, retries left: {retries}", category='ERROR')
            if retries <= 0:
                break
            time.sleep(3)

    driver.quit()
    gc.collect()
    logs.log(message=f"Completed fetching {records_processed} tenders, skipped {skipped_count} (Threshold: {threshold})", category='INFO')


# ---------------- EXECUTION ---------------- #
if __name__ == "__main__":
    # Fetch Tenders
    fatch_data(fatch_url=TANDER_URL, csv_file_path=tander_csv_file, state_find=1)
    csv_to_json_process(csv_file_path=tander_csv_file, json_file_path=tander_json_file)
    logs.log(message="✅ Completed tender data fetch & JSON conversion", category='INFO')

    # Fetch Corrigendums
    fatch_data(fatch_url=CORRIGENDUMS_URL, csv_file_path=corrigendums_csv_file)
    csv_to_json_process(csv_file_path=corrigendums_csv_file, json_file_path=corrigendums_json_file)
    logs.log(message="✅ Completed corrigendums data fetch & JSON conversion", category='INFO')

    logs.log(message="<---------------- END OF SCRIPT ---------------->", category='INFO')
