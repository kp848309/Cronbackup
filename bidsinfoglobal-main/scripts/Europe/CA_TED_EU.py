from datetime import datetime, timedelta
import re
import time
import warnings
import logging

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.common.keys import Keys

from bidsinfoglobal import bigclass, functions as fn, output_json, logs, config


URL = "https://ted.europa.eu/en/search/result?notice-type=can-standard%2Ccan-social%2Ccan-desg%2Ccan-tran&search-scope=ACTIVE"
WEB_URL_NAME = "TED_EU"
SCRIPT_NAME = "CA_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = '%d/%m/%Y'
START_DAYS_AGO = 1
END_DAYS_AGO = 0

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

        self.json_saver = output_json.DataSaver(SCRIPT_NAME, fields=config.CA_FIELDS)

        try:
            self.main()
        except Exception as e:
            self.logger.log(message=f"Exception while running script.",
                            category='ERROR', exception=e)

        # Save any unsaved data to json
        self.json_saver.save_to_json()
        self.logger.log(f"All data stored as JSON.",
                        category='INFO')

    def main(self):
        # Setting up the chromedriver
        try:
            options = Options()
            options.add_argument('--headless')
            self.driver = webdriver.Firefox(options=options)
            self.logger.log(message=f"Initialized chromedriver.",
                            category='INFO')
        except Exception as e:
            self.logger.log(message="Chromedriver could not be initialized. TERMINATING SCRIPT.",
                            category='CRITICAL', exception=e)

        # Looping until the website redirects to page 1
        while True:
            # Loading website
            try:
                fn.load_page(self.driver, url=f'{URL}&publication-date-from={self.get_days_ago(START_DAYS_AGO)}&publication-date-to={self.get_days_ago(END_DAYS_AGO)}&page={self.pages_parsed + 1}')

                # Accessing the url after the page has loaded
                WebDriverWait(self.driver, timeout=10).until(
                    EC.presence_of_element_located((By.XPATH, '/html/body/div[2]/div/div/div/div[4]/div/section/div/div/div[3]/div/div/section/div/div/div/div/form/div/div[2]/table'))
                )

                try:
                    WebDriverWait(self.driver, timeout=10).until(
                        EC.presence_of_element_located((By.XPATH, '/html/body/div[2]/div/div/div/div[4]/div/section/div/div/div[3]/div/div/section/div/div/div/div/form/div/div[2]/div[3]/div[1]'))
                    )
                except:
                    self.logger.log(message='There are no records to be scraped within the given date threshold.')
                    exit()

                url = self.driver.current_url
                page_num_pattern = r'page=(\d+)'

                # Checking if page number in URL is 1
                if int(re.findall(page_num_pattern, url)[0]) == 1 and self.pages_parsed > 0:
                    self.logger.log(message=f"{self.total_scraped} records have been scraped from {self.pages_parsed} pages.",
                                    category='INFO')
                    break

                self.logger.log(message=f"Webpage loaded successfully at page {self.pages_parsed + 1}.",
                                category='INFO')
            except Exception as e:
                self.logger.log(message="Page could not be loaded. TERMINATING SCRIPT.",
                                category='CRITICAL', exception=e)
                self.driver.quit()
                return

            self.driver.maximize_window()
            self.parse_table()

            # Moving to the next page after page has been parsed
            self.pages_parsed += 1
            self.logger.log(message=f"Pages parsed: {self.pages_parsed}",
                            category='INFO')

            time.sleep(3)
        self.driver.quit()

    def parse_table(self):
        MAX_RETRIES = 2
        row_index = 1
        retries = MAX_RETRIES

        table_rows = WebDriverWait(self.driver, timeout=5).until(
            EC.presence_of_all_elements_located((By.XPATH, '/html/body/div[2]/div/div/div/div[4]/div/section/div/div/div[3]/div/div/section/div/div/div/div/form/div/div[2]/table/tbody/tr'))
        )

        # Parsing through all rows in the current page
        while row_index <= len(table_rows):
            try:
                table_row = WebDriverWait(self.driver, timeout=3).until(
                    EC.presence_of_element_located((By.XPATH, f'/html/body/div[2]/div/div/div/div[4]/div/section/div/div/div[3]/div/div/section/div/div/div/div/form/div/div[2]/table/tbody/tr[{row_index}]'))
                )
                self.logger.log(message=f'Parsing document {row_index} of page {self.pages_parsed + 1}.',
                                category='INFO')

                # Initializing contract awards object
                self.ca = bigclass.ContractAwards(WEB_URL_NAME)
                self.ca.data['awards_published_date'] = fn.get_dwt()
                self.set_static_values()

                # Collecting fields that are available in table
                notice_no_anchor = table_row.find_element(By.XPATH, './td[2]/a')
                self.ca.data['uid'] = self.ca.data['tender_notice_no'] = notice_no_anchor.text
                self.logger.log(message=f'Successfully scraped tender_no field.',
                                category='DEBUG')

                # Parsing the document with one retry
                try:
                    # Opening the link in a new tab
                    notice_no_anchor.send_keys(Keys.CONTROL + Keys.RETURN)
                    self.goto_tab(1)
                    self.parse_doc()
                except Exception as e:
                    self.logger.log("Error parsing document. Retrying again.",
                                    category="ERROR", exception=e)
                    self.goto_tab(0)
                    self.clear_extra_tabs()
                    try:
                        # Opening the link in a new tab
                        notice_no_anchor.send_keys(Keys.CONTROL + Keys.RETURN)
                        self.goto_tab(1)
                        self.parse_doc()
                    except Exception as e:
                        self.logger.log("Cannot parse document. Moving on to the next one.",
                                        category="ERROR", exception=e)

                # Defaulting to the first tab and clearing any extra tabs
                self.goto_tab(0)
                self.clear_extra_tabs()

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

    def set_static_values(self):
        # Filling in static fields
        self.ca.data['telephone_no'] = "Refer Documents"
        self.ca.data['fax_number'] = "Refer Documents"
        self.ca.data['contact_person'] = "Refer Documents"
        self.ca.data['regions'] = "Europe"

    def goto_tab(self, n):
        self.driver.switch_to.window(self.driver.window_handles[n])

    def clear_extra_tabs(self):
        for tab in self.driver.window_handles[1:]:
            self.driver.switch_to.window(tab)
            self.driver.close()
        self.driver.switch_to.window(self.driver.window_handles[0])

    def parse_doc(self):
        section_map = {
            "section1_": self.parse_buyer,
            "section2_": self.parse_procedure,
            "section6_": self.parse_results,
            "section8_": self.parse_org,
            "section11_": self.parse_notice_info
        }
        curr_section = None

        # Collecting data
        notice = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_all_elements_located((By.CSS_SELECTOR, '#notice > div'))
        )

        for div in notice:
            div_id = div.get_attribute('id')
            if not div_id:
                if curr_section:
                    section_map[curr_section](div)
                continue

            for section in section_map.keys():
                if div_id.startswith(section):
                    curr_section = section

        # Adding data to log queue
        self.clean_data()
        self.json_saver.update(self.ca.data)
        self.logger.log(message=f'Document data added to csv.',
                        category='INFO')

        self.total_scraped += 1
        self.logger.log(message=f"Documents scraped in this session: {self.total_scraped}. Current Page: {self.pages_parsed + 1}",
                        category='INFO')

    def parse_buyer(self, subsection):
        data_map = {
            "official name": "org_name",
            "email": "email"
        }

        self.parse_subsection(subsection, data_map)

    def parse_procedure(self, subsection):
        data_map = {
            "title": "title",
            "description": "description",
            "main classification (cpv)": "cpv_codes",
        }

        self.parse_subsection(subsection, data_map)

        for sub_subsection in subsection.find_elements(By.CSS_SELECTOR, ':scope > div.subsection-content'):
            self.parse_subsection(sub_subsection, data_map)

    def parse_results(self, subsection):
        data_map = {
            "official name": "contractor_details"
        }

        self.parse_subsection(subsection, data_map)

        for sub_subsection in subsection.find_elements(By.CSS_SELECTOR, ':scope > div.subsection-content'):
            self.parse_subsection(sub_subsection, data_map)

    def parse_notice_info(self, subsection):
        data_map = {
            "publication date": "original_awards_publish_date"
        }

        self.parse_subsection(subsection, data_map)

        for sub_subsection in subsection.find_elements(By.CSS_SELECTOR, ':scope > div.subsection-content'):
            self.parse_subsection(sub_subsection, data_map)

    def parse_subsection(self, subsection, data_map):
        postal = town = postcode = subdiv = country = None
        data_divs = subsection.find_elements(By.CSS_SELECTOR, ':scope > div:not([class])')

        for data_div in data_divs:
            lines = data_div.text.strip().lower()
            for line in lines.split('\n'):
                if ': ' not in line:
                    if self.ca.data['funding_agency'] is None and line.startswith('procurement project'):
                        if 'fully financed with eu funds' in line or 'partially financed with eu funds' in line:
                            self.ca.data['funding_agency'] = 'European Union'
                            self.logger.log(message="Successfully scraped funding_agency field.",
                                            category='DEBUG')
                        elif 'not financed with eu funds' in line or 'bth conditions are not given' in line:
                            self.ca.data['funding_agency'] = 'European Union'
                            self.logger.log(message="Successfully scraped funding_agency field.",
                                            category='DEBUG')
                else:
                    label, data = line.split(': ', maxsplit=1)

                    # Mapping address fields
                    if self.ca.data['project_location'] is None:
                        match label:
                            case 'postal address':
                                postal = data
                            case 'town':
                                town = data
                            case 'postcode':
                                postcode = data
                            case 'country subdivision' | 'country subdivision (nuts)':
                                subdiv = data
                            case 'country':
                                country = data

                    if label in data_map.keys():
                        field = data_map[label]
                        if self.ca.data[field] is None:
                            self.ca.data[field] = data
                            self.logger.log(message=f"Successfully scraped {field} field.",
                                            category='DEBUG')

        if (postal is not None) or (town is not None) or (postcode is not None) or (subdiv is not None):
            self.ca.data['project_location'] = self.form_address(postal, town, postcode, subdiv, country)
            self.logger.log(message=f"Successfully scraped project_location field.",
                            category='DEBUG')

    def parse_org(self, subsection):
        if self.ca.data['org_address'] is not None:
            return

        postal = town = postcode = subdiv = country = None

        for data_div in subsection.find_elements(By.CSS_SELECTOR, ':scope > div:not([class])'):
            try:
                label = data_div.find_element(By.CSS_SELECTOR, ':scope > span.label').text.lower().strip()
                data = data_div.find_element(By.CSS_SELECTOR, ':scope > span.data').text.strip()
            except:
                continue

            if label == 'official name' and data.lower() != self.ca.data['org_name']:
                return

            match label:
                case 'postal address':
                    postal = data
                case 'town':
                    town = data
                case 'postcode':
                    postcode = data
                case 'country subdivision' | 'country subdivision (nuts)':
                    subdiv = data
                case 'country':
                    country = data

                case 'telephone':
                    self.ca.data['telephone_no'] = data
                    self.logger.log(message=f"Successfully scraped telephone_no field.",
                                    category='DEBUG')

        if (postal is not None) or (town is not None) or (postcode is not None) or (subdiv is not None):
            self.ca.data['org_address'] = self.form_address(postal, town, postcode, subdiv, country)
            self.logger.log(message=f"Successfully scraped org_address field.",
                            category='DEBUG')

    def clean_data(self):
        # Cleaning data and additional formatting
        try:
            if self.ca.data['original_awards_publish_date']:
                self.ca.data['original_awards_publish_date'] = fn.format_date(self.ca.data['original_awards_publish_date'], EXISTING_DATE_FORMAT)

            if self.ca.data['cpv_codes']:
                self.ca.data['cpv_codes'] = self.ca.data['cpv_codes'].split()[0]

            self.ca.cleanup(translate_fields=['org_name', 'org_address', 'title', 'project_location', 'contractor_details', 'description', 'cpv_codes'])

            self.logger.log(message=f'Successfully cleaned and formatted document fields.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message=f'Error cleaning up the document fields.',
                            category='ERROR', exception=e)

    def form_address(self, postal, town, postcode, subdiv, country):
        address = []
        for i in [postal, town, postcode, subdiv, country]:
            if i is not None:
                address.append(i)

        return ', '.join(address)

    @staticmethod
    def get_days_ago(days_ago):
        date = (datetime.today() - timedelta(days=days_ago)).date()
        return date.strftime('%Y%m%d')


if __name__ == '__main__':
    try:
        Scraper()
    except Exception as e:
        logger.log(message="Error while running script.",
                   category='ERROR', exception=e)
