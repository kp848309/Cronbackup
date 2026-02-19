import time
from datetime import datetime, timedelta

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC

from bidsinfoglobal import bigclass, functions as fn, output_json, logs, config

START_DAYS_AGO = 1
END_DAYS_AGO = 0

logger = logs.Logging("TD_OeffentlicheVergabe")


class Scraper:
    def __init__(self):
        self.URL = r"https://www.oeffentlichevergabe.de/ui/en/search/"
        self.WEB_URL_NAME = "OeffentlicheVergabe"
        self.EXISTING_DATE_FORMAT = '%m/%d/%Y'
        self.EXISTING_DATETIME_FORMAT = '%m/%d/%Y, %H:%M'
        self.total_scraped = 0
        self.pages_parsed = 0

        self.td = bigclass.Tenders(self.WEB_URL_NAME)

        self.logger = logger
        self.json_saver = output_json.DataSaver(self.td.data['script_name'], fields=config.TD_FIELDS)

        # Filling in static fields
        self.td.data['tender_type'] = "Live"
        self.td.data['tender_competition'] = "Not-Specified"
        self.td.data['country'] = "Germany"
        self.td.data['regions'] = "West Europe, Europe"
        self.td.data['emd'] = "Refer Documents"
        self.td.data['estimated_cost'] = "Refer Documents"

        try:
            self.main()
        except Exception as e:
            self.logger.log(message=f"Exception while running script.",
                            category='ERROR', exception=e)

        # Save any unsaved data to json
        self.json_saver.save_to_json()
        self.logger.log(f"All data stored as JSON. SCRAPED {self.total_scraped} documents.",
                        category='INFO')

    def main(self):
        status = "CONTINUE"

        while status == "CONTINUE":
            # Setting up the chromedriver
            try:
                self.driver = fn.init_chrome_driver(options_list=['--incognito', '--headless'])
                self.logger.log(message=f"Initialized chromedriver.",
                                category='INFO')
            except Exception as e:
                self.logger.log(message="Chromedriver could not be initialized. TERMINATING SCRIPT.",
                                category='CRITICAL', exception=e)

            # Loading website
            try:
                fn.load_page(self.driver, url=self.URL)
                self.driver.maximize_window()
                self.logger.log(message=f"Webpage loaded successfully.",
                                category='INFO')
            except Exception as e:
                self.logger.log(message="Page could not be loaded. TERMINATING SCRIPT.",
                                category='CRITICAL', exception=e)

            self.logger.log(message=f"Navigating to page: {self.pages_parsed + 1}",
                            category='INFO')
            for i in range(self.pages_parsed):
                self.goto_next_page()

            self.set_page_entries_to_100()
            self.set_filters()

            status = self.parse_table()
            self.driver.quit()

    def set_page_entries_to_100(self):
        select_page_entry_dropdown = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_element_located((By.ID, "selectedPageSizeId"))
        )
        Select(select_page_entry_dropdown).select_by_value("100")

    def set_filters(self):
        # Applying Published Date filters
        published_button = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_element_located((By.XPATH, '/html/body/div/div[1]/main/div/div[1]/div[1]/div[2]/section[1]/div/button[3]'))
        )
        published_button.click()

        dropdown = WebDriverWait(self.driver, timeout=3).until(
            EC.visibility_of_element_located((By.XPATH, '/html/body/div/div[3]/div/div/div[2]/div/label/select'))
        )
        from_date_field = WebDriverWait(self.driver, timeout=3).until(
            EC.visibility_of_element_located((By.XPATH, '/html/body/div/div[3]/div/div/div[2]/div/div[1]/label/input'))
        )
        to_date_field = WebDriverWait(self.driver, timeout=3).until(
            EC.visibility_of_element_located((By.XPATH, '/html/body/div/div[3]/div/div/div[2]/div/div[2]/label/input'))
        )

        # Select custom time setting
        Select(dropdown).select_by_value("-1")

        # Setting the start and end days ago fields
        published_from = self.get_days_ago(START_DAYS_AGO)
        from_date_field.send_keys(published_from)
        self.logger.log(message=f"Published-from date set to {published_from}",
                        category='INFO')

        published_to = self.get_days_ago(END_DAYS_AGO)
        to_date_field.send_keys(published_to)
        self.logger.log(message=f"Published-to date set to {published_to}",
                        category='INFO')

        # Click Apply button
        apply_button = WebDriverWait(self.driver, timeout=5).until(
            EC.element_to_be_clickable((By.XPATH, '/html/body/div/div[3]/div/div/div[3]/button[2]'))
        )
        self.driver.execute_script("arguments[0].click();", apply_button)
        self.logger.log(message="Published date filters applied",
                        category='INFO')

        # Applying Notice Type filters
        notice_type_button = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_element_located(
                (By.XPATH, '/html/body/div/div/main/div/div[1]/div[1]/div[2]/section[1]/div/button[6]'))
        )
        notice_type_button.click()

        # De-select Notice Type Competition and select Result
        notice_types = WebDriverWait(self.driver, timeout=3).until(
            EC.visibility_of_all_elements_located((By.CSS_SELECTOR,
                                                   '#app > div.v-dialog__content.v-dialog__content--active > div > div > div.v-card__text > div > div > div'))
        )

        notice_types[0].click()
        self.logger.log(message="Notice type 'Planning' selected.",
                        category='INFO')

        # Click Apply button
        apply_button = self.driver.find_element(By.XPATH, '/html/body/div/div[3]/div/div/div[3]/button[2]')
        apply_button.click()
        self.logger.log(message="Notice type filters applied",
                        category='INFO')

    def parse_table(self):
        MAX_RETRIES = 3
        row_index = 1
        retries = MAX_RETRIES

        total_page_entries = len(WebDriverWait(self.driver, timeout=5).until(
            EC.presence_of_all_elements_located((By.XPATH, '/html/body/div/div[1]/main/div/div[1]/div[1]/div[3]/div'))
        ))

        # Parsing through all the rows in current page
        while row_index <= total_page_entries:
            try:
                WebDriverWait(self.driver, timeout=5).until(
                    EC.presence_of_element_located((By.XPATH,
                                                    f'/html/body/div[1]/div/main/div/div[1]/div[1]/div[3]/div[{row_index}]/div/a/ul/li[1]'))
                )

                table_row = self.driver.find_element(By.XPATH,
                                                     f'/html/body/div[1]/div/main/div/div[1]/div[1]/div[3]/div[{row_index}]')
                self.logger.log(message=f'Parsing document {row_index} of page {self.pages_parsed + 1} for scraping.',
                                category='DEBUG')

                self.td.data['published_date'] = fn.get_dwt()

                # Collecting fields that are available in table
                published_date = table_row.find_element(By.XPATH, './div/a/ul/li[1]').text
                self.td.data['original_published_date'] = fn.format_date(published_date, self.EXISTING_DATE_FORMAT)
                self.logger.log(message=f'Successfully scraped original_published_date field.',
                                category='DEBUG')

                # Parsing the document with one retry
                button = table_row.find_element(By.XPATH, './div/a')
                self.driver.execute_script("arguments[0].click();", button)
                try:
                    self.parse_doc()
                except Exception as e:
                    self.logger.log("Error parsing document. Retrying again.",
                                    category="ERROR", exception=e)
                    try:
                        self.parse_doc()
                    except Exception as e:
                        self.logger.log("Cannot parse document. Moving on to the next one.",
                                        category="ERROR", exception=e)

                self.driver.back()
                self.logger.log(message=f'Going back to the previous page',
                                category='DEBUG')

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
                    time.sleep(1)

        # Moving to the next page after page has been parsed
        self.pages_parsed += 1
        self.logger.log(message=f"Pages parsed: {self.pages_parsed}",
                        category='INFO')
        if self.goto_next_page():
            self.logger.log(message='Rebooting driver.',
                            category='INFO')
            return "CONTINUE"

    def goto_next_page(self):
        next_page_button = WebDriverWait(self.driver, timeout=5).until(
            EC.presence_of_element_located((By.XPATH,
                                            '/html/body/div/div[1]/main/div/div[1]/div[2]/div/div/nav/ul/li[last()]/button'))
        )

        if 'disabled' in next_page_button.get_attribute('class'):
            self.logger.log(message=f"No more pages to parse.",
                            category='INFO')
            return False

        self.driver.execute_script("arguments[0].click();", next_page_button)
        time.sleep(1)
        return True

    def parse_doc(self):
        WebDriverWait(self.driver, 10).until(
            EC.presence_of_element_located((By.XPATH,
                                            '/html/body/div[1]/div/main/div/div[1]/div[1]/div[2]/div[1]/div[2]/div/div/div[2]/div/div[2]/div/dl/div[1]'))
        )
        self.logger.log(message=f'Opened document for scraping data.',
                        category='DEBUG')

        self.td.data['documents'] = self.driver.current_url

        tab_panel = self.driver.find_element(By.ID, 'tabpanel-0')

        # Collecting the closing_date from short info
        try:
            self.td.data['closing_date'] = 'Refer Document'
            for row in tab_panel.find_elements(By.CSS_SELECTOR, 'div.sip > div > dl > div'):
                title, value = row.find_element(By.TAG_NAME, 'dt').text, row.find_element(By.TAG_NAME, 'dd').text
                if title.strip() == "Participation/Offer Deadline":
                    self.td.data['closing_date'] = fn.format_date(value, self.EXISTING_DATETIME_FORMAT)
            self.logger.log(message=f'Successfully scraped closing_date field.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message=f'Could not scrape closing_date field.',
                            category='WARNING', exception=e)
            self.td.data['closing_date'] = 'Refer Document'

        # Looping through the details section to collect data
        for section in tab_panel.find_elements(By.XPATH, './div[@data-v-a7fac571]/div[@data-v-a7fac571]'):
            try:
                title, element, expand_button_div = section.find_elements(By.CSS_SELECTOR, ':scope > div > div')
                title = title.text.strip()
                if title == "SUBJECT OF ORDER":
                    try:
                        expand_button = expand_button_div.find_element(By.CSS_SELECTOR, ':scope > button')
                        self.driver.execute_script("arguments[0].click();", expand_button)
                    except:
                        pass
                    self.parse_subject_of_order(element)
                elif title == "CLIENT":
                    try:
                        expand_button = expand_button_div.find_element(By.CSS_SELECTOR, ':scope > button')
                        self.driver.execute_script("arguments[0].click();", expand_button)
                    except:
                        pass
                    self.parse_client(element)
            except:
                pass

        self.td.cleanup(filler='', translate_fields=['description', 'authority_name', 'address', 'tender_title'])

        # Script specific data cleaning and formatting
        try:
            if self.td.data['cpv_codes'] is not None:
                try:
                    self.td.data['cpv_codes'] = self.td.data['cpv_codes'][:self.td.data['cpv_codes'].index(')') + 1]
                except:
                    pass
            self.logger.log(message=f'Data cleaned and formatted.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message="Error cleaning up data.",
                            category='ERROR', exception=e)

        # Adding data to log queue
        self.json_saver.update(self.td.data)
        self.logger.log(message=f'Document data added to csv.',
                        category='DEBUG')

        self.total_scraped += 1
        self.logger.log(
            message=f"Documents scraped in this session: {self.total_scraped}. Current Page: {self.pages_parsed + 1}",
            category='INFO')

    def parse_subject_of_order(self, element):
        # Setting default values as 'Refer Documents'
        for field in ('tender_title', 'description', 'cpv_codes'):
            self.td.data[field] = 'Refer Documents'

        # Parsing through all the fields and matching their fieldnames to extract values
        for field in element.find_elements(By.XPATH, './div/div'):
            if field.get_attribute('style') == 'display: none;':
                continue
            title = field.find_element(By.XPATH, './h4').text
            if title not in ("Title", "Description", "Main Classification Code"):
                continue
            value = field.find_element(By.TAG_NAME, 'p').text

            if title == "Title":
                try:
                    self.td.data['tender_title'] = value
                    self.logger.log(message=f'Successfully scraped tender_title field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message=f'Could not scrape tender_title field.',
                                    category='WARNING', exception=e)
            elif title == "Description":
                try:
                    self.td.data['description'] = value
                    self.logger.log(message=f'Successfully scraped description field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message=f'Could not scrape description field.',
                                    category='WARNING', exception=e)
            elif title == "Main Classification Code":
                try:
                    self.td.data['cpv_codes'] = value
                    self.logger.log(message=f'Successfully scraped cpv_codes field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message=f'Could not scrape cpv_codes field.',
                                    category='WARNING', exception=e)

    def parse_client(self, element):
        street = postcode = country_subdiv = country_code = None

        # Setting default values as 'Refer Documents'
        for field in ('authority_name', 'telephone', 'email', 'contact_person'):
            self.td.data[field] = 'Refer Documents'

        # Parsing through all the fields and matching their fieldnames to extract values
        for field in element.find_elements(By.XPATH, './div/div'):
            if field.get_attribute('style') == 'display: none;':
                continue
            title = field.find_element(By.XPATH, './h4').text.strip()
            if title not in (
            "Name", "Contact Telephone Number", "Contact Email Address", "Contact Point", "Street", "Postcode, City",
            "Country Subdivision", "Country Code"):
                continue
            value = field.find_element(By.TAG_NAME, 'p').text

            if title == "Name":
                try:
                    self.td.data['authority_name'] = value
                    self.logger.log(message=f'Successfully scraped authority_name field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message=f'Could not scrape authority_name field.',
                                    category='WARNING', exception=e)
            elif title == "Contact Telephone Number":
                try:
                    self.td.data['telephone'] = value
                    self.logger.log(message=f'Successfully scraped telephone field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message=f'Could not scrape telephone field.',
                                    category='WARNING', exception=e)
            elif title == "Contact Email Address":
                try:
                    self.td.data['email'] = value
                    self.logger.log(message=f'Successfully scraped email field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message=f'Could not scrape email field.',
                                    category='WARNING', exception=e)
            elif title == "Contact Point":
                try:
                    self.td.data['contact_person'] = value
                    self.logger.log(message=f'Successfully scraped contact_person field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message=f'Could not scrape contact_person field.',
                                    category='WARNING', exception=e)
            # Collecting fields for address
            elif title == "Street":
                try:
                    street = value
                except:
                    pass
            elif title == "Postcode, City":
                try:
                    postcode = value
                except:
                    pass
            elif title == "Country Subdivision":
                try:
                    country_subdiv = value
                except:
                    pass
            elif title == "Country Code":
                try:
                    country_code = value
                except:
                    pass

        self.td.data['address'] = self.form_address((street, postcode, country_subdiv, country_code))
        self.logger.log(message=f'Successfully scraped address field.',
                        category='DEBUG')

    def form_address(self, address_elements):
        address_list = []
        for item in address_elements:
            if item is not None:
                address_list.append(item)

        return ', '.join(address_list)

    @staticmethod
    def get_days_ago(days_ago):
        date = (datetime.today() - timedelta(days=days_ago)).date()
        return date.strftime('%d-%m-%Y')


if __name__ == '__main__':
    try:
        Scraper()
    except Exception as e:
        logger.log(message="Error while running script.",
                   category='ERROR', exception=e)
