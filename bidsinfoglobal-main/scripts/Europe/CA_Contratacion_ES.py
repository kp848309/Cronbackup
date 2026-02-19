import time
import warnings
import logging
from datetime import datetime, timedelta

from deep_translator import GoogleTranslator
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains

from bidsinfoglobal import bigclass, functions as fn, output_json, logs, config


URL = "https://contrataciondelestado.es/wps/portal/!ut/p/b1/jY7LDoIwFES_xS-4l1IKLEt5BwXloe2GsDAGw2Nj_H6rcWtldpOckxlQIAnxGHWZReECahme4214jOsyTO-uWE-jUog4JejVdoikCNuWpbomjgakCSDbfMcWtMu7itVZgpilcVi0lqN1ts3HH-H4zz-DMiPkC5gufgDDh0O6zleQGnN73kVHnvk2lsFJD-XVvqkSYiFSaECKAGY1xbGf3enAdy-Eq6Nr/dl4/d5/L2dBISEvZ0FBIS9nQSEh/pw/Z7_AVEQAI930OBRD02JPMTPG21004/act/id=0/p=javax.servlet.include.path_info=QCPjspQCPbusquedaQCPFormularioBusqueda.jsp/586987865180/-/"
WEB_URL_NAME = "Contratacion_ES"
SCRIPT_NAME = "CA_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = '%d/%m/%Y'
START_DAYS_AGO = 1
END_DAYS_AGO = 0
START_PAGE = 1
scrape_complete = False
scrape_retries = 1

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

        self.main()

        # Save any unsaved data to json
        self.json_saver.save_to_json()
        self.logger.log(f"All data stored as JSON. SCRAPED {self.total_scraped} documents.",
                        category='INFO')

    def main(self, start_page=START_PAGE):
        global scrape_retries
        try:
            # Setting up the chromedriver
            try:
                self.driver = fn.init_chrome_driver(options_list=['--headless', '--disable-gpu',
            '--no-sandbox','--disable-dev-shm-usage'], translate=True)
                self.logger.log(message=f"Initialized chromedriver.",
                                category='INFO')
            except Exception as e:
                self.logger.log(message="Chromedriver could not be initialized. TERMINATING SCRIPT.",
                                category='CRITICAL', exception=e)

            # Loading website
            try:
                fn.load_page(self.driver, url=URL)
                self.logger.log(message=f"Webpage loaded successfully.",
                                category='INFO')
            except Exception as e:
                self.logger.log(message="Page could not be loaded. TERMINATING SCRIPT.",
                                category='CRITICAL', exception=e)

            self.set_state()
            self.click_search_button()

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

    def set_state(self):
        # Setting state to 'published'
        try:
            state_select = WebDriverWait(self.driver, timeout=3).until(
                EC.presence_of_element_located((By.ID, 'viewns_Z7_AVEQAI930OBRD02JPMTPG21004_:form1:estadoLici'))
            )
            Select(state_select).select_by_value('ADJ')
            self.logger.log(message="State set to 'Awarded'.",
                            category='INFO')
        except Exception as e:
            self.logger.log(message="Error setting state to 'Awarded'.",
                            category='ERROR', exception=e)

        # Setting published date filter
        try:
            pub_from_input = WebDriverWait(self.driver, timeout=3).until(
                EC.presence_of_element_located(
                    (By.ID, 'viewns_Z7_AVEQAI930OBRD02JPMTPG21004_:form1:textMinFecAnuncioMAQ2'))
            )

            pub_to_input = WebDriverWait(self.driver, timeout=3).until(
                EC.presence_of_element_located(
                    (By.ID, 'viewns_Z7_AVEQAI930OBRD02JPMTPG21004_:form1:textMaxFecAnuncioMAQ'))
            )

            pub_from_input.send_keys(self.get_days_ago(START_DAYS_AGO))
            pub_to_input.send_keys(self.get_days_ago(END_DAYS_AGO))
            self.logger.log(message="Published date filter set.",
                            category='INFO')
        except Exception as e:
            self.logger.log(message="Error setting published date filter.",
                            category='ERROR', exception=e)

    def click_search_button(self):
        # Clicking the search button
        try:
            button = WebDriverWait(self.driver, timeout=3).until(
                EC.presence_of_element_located((By.ID, 'viewns_Z7_AVEQAI930OBRD02JPMTPG21004_:form1:button1'))
            )
            self.driver.execute_script("arguments[0].click();", button)
            self.logger.log(message="Search button clicked.",
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message="Error clicking on the search button.",
                            category='ERROR', exception=e)

    def parse_table(self):
        global scrape_retries, scrape_complete
        MAX_RETRIES = 2
        row_index = 1
        retries = MAX_RETRIES

        table_rows = WebDriverWait(self.driver, timeout=30).until(
            EC.presence_of_all_elements_located((By.CSS_SELECTOR, '#myTablaBusquedaCustom > tbody > tr'))
        )
        # Parsing through all rows in the current page
        while row_index <= len(table_rows):
            try:
                date_in_range = False
                table_row = WebDriverWait(self.driver, timeout=10).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, f'#myTablaBusquedaCustom > tbody > tr:nth-child({row_index})'))
                )
                self.driver.execute_script("arguments[0].scrollIntoView();", table_row)
                self.logger.log(message=f'Parsing document {row_index} of page {self.pages_parsed + 1}.',
                                category='INFO')

                self.clear_extra_tabs()

                # Initializing tender object
                self.ca = bigclass.ContractAwards(WEB_URL_NAME)
                self.ca.data['awards_published_date'] = fn.get_dwt()
                self.set_static_values()

                # Collecting fields that are available in table
                try:
                    self.ca.data['title'] = table_row.find_element(By.XPATH, './td[1]/div[2]').text
                    self.logger.log(message='Successfully scraped title field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping title field.',
                                    category='ERROR', exception=e)

                try:
                    self.ca.data['org_name'] = table_row.find_element(By.XPATH, './td[6]').text
                    self.logger.log(message='Successfully scraped org_name field.',
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message='Error scraping org_name field.',
                                    category='ERROR', exception=e)

                # Opening document in new tab
                try:
                    document_link = table_row.find_element(By.XPATH, './td[1]/div[1]/a[2]')
                    self.driver.execute_script("arguments[0].click();", document_link)
                    self.goto_tab(1)
                    self.logger.log(message="Successfully opened document page.",
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message="Error opening document page.",
                                    category='ERROR', exception=e)

                # Parsing the document page with one retry
                try:
                    self.parse_doc()
                    self.driver.close()
                except Exception as e:
                    self.logger.log("Error parsing document page. Retrying again.",
                                    category="ERROR", exception=e)

                    try:
                        self.parse_doc()
                        self.driver.close()
                    except Exception as e:
                        self.logger.log("Cannot parse document page. Moving on.",
                                        category="ERROR", exception=e)

                self.goto_tab(0)

                # Opening the Contractor Profile page and switching to it
                try:
                    contractor_profile_link = WebDriverWait(table_row, timeout=5).until(
                        EC.presence_of_element_located((By.XPATH, './td[6]/a'))
                    )
                    ActionChains(self.driver).key_down(Keys.CONTROL).click(contractor_profile_link).key_up(Keys.CONTROL).perform()
                    self.goto_tab(1)
                    parse_contractor_profile = True
                    self.logger.log(message="Successfully opened Contractor Profile page.",
                                    category='DEBUG')
                except Exception as e:
                    self.logger.log(message="Error opening Contractor Profile page.",
                                    category='ERROR')

                    parse_contractor_profile = False

                # Parsing the Contractor Profile page with one retry
                if parse_contractor_profile:
                    try:
                        self.parse_contractor_profile()
                        self.driver.close()
                    except Exception as e:
                        self.logger.log("Error parsing Contractor Profile page. Retrying again.",
                                        category="ERROR", exception=e)

                        try:
                            self.parse_contractor_profile()
                            self.driver.close()
                        except Exception as e:
                            self.logger.log("Cannot parse Contractor Profile page. Moving on.",
                                            category="ERROR", exception=e)

                    self.goto_tab(0)

                # Cleaning and Storing Data
                self.clean_data()
                self.json_saver.update_ca(self.ca.data)
                self.logger.log(message=f'Document data added to csv.',
                                category='INFO')

                self.total_scraped += 1
                self.logger.log(
                    message=f"Documents scraped in this session: {self.total_scraped}. Current Page: {self.pages_parsed + 1}",
                    category='INFO')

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

        # Moving to the next page after page has been parsed
        self.pages_parsed += 1
        self.logger.log(message=f"Pages parsed: {self.pages_parsed}",
                        category='INFO')
        if self.goto_next_page():
            scrape_retries = 1
            self.parse_table()
        else:
            scrape_complete = True

    def set_static_values(self):
        # Filling in static fields
        self.ca.data['funding_agency'] = "Self-Funded"
        self.ca.data['project_location'] = "Spain"
        self.ca.data['regions'] = "South Europe, Europe"

    def goto_next_page(self):
        try:
            next_page_button = WebDriverWait(self.driver, timeout=5).until(
                EC.presence_of_element_located((By.ID, 'viewns_Z7_AVEQAI930OBRD02JPMTPG21004_:form1:footerSiguiente'))
            )
            self.driver.execute_script("arguments[0].click();", next_page_button)
            time.sleep(1)
            return True
        except:
            return False

    def goto_tab(self, n):
        self.driver.switch_to.window(self.driver.window_handles[n])

    def clear_extra_tabs(self):
        for tab in self.driver.window_handles[1:]:
            self.driver.switch_to.window(tab)
            self.driver.close()
        self.driver.switch_to.window(self.driver.window_handles[0])

    def parse_doc(self):
        print(self.driver.current_url)
        try:
            # Try to collect published date with one selector. If not found, try with another
            selector1 = '#myTablaDetalleVISUOE > tbody > tr.rowClass1 > td.fechaPubLeft.padding0punto2 > div'
            selector2 = '#myTablaDetallePublicacionesPlatAgreVISUOE > tbody > tr.rowClass1 > td:nth-child(1) > div'
            try:
                published_date = WebDriverWait(self.driver, timeout=3).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, selector1))
                )
            except:
                published_date = WebDriverWait(self.driver, timeout=3).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, selector2))
                )

            published_date = self.driver.execute_script("return arguments[0].textContent;", published_date).split()[0]

            published_date = fn.format_date(published_date, EXISTING_DATE_FORMAT)

            self.ca.data['original_awards_publish_date'] = published_date
            self.logger.log(message='Successfully scraped original_awards_publish_date field.',
                            category='DEBUG')
        except:
            self.logger.log(message='Could not scrape original_awards_publish_date field.',
                            category='WARNING')

        try:
            self.ca.data['tender_notice_no'] = self.driver.find_element(By.ID, 'viewns_Z7_AVEQAI930OBRD02JPMTPG21006_:form1:text_Expediente').text
            self.ca.data['uid'] = self.ca.data['tender_notice_no']
            self.logger.log(message='Successfully scraped tender_notice_no field.',
                            category='DEBUG')
        except:
            self.logger.log(message='Could not scrape tender_notice_no field.',
                            category='WARNING')

        try:
            self.ca.data['description'] = self.driver.find_element(By.ID, 'viewns_Z7_AVEQAI930OBRD02JPMTPG21006_:form1:text_ObjetoContrato').text
            self.logger.log(message='Successfully scraped description field.',
                            category='DEBUG')
        except:
            self.logger.log(message='Could not scrape description field.',
                            category='WARNING')

        try:
            self.ca.data['contractor_details'] = self.driver.find_element(By.XPATH, '/html/body/div[1]/div/div[2]/div[2]/div/div/div/div[2]/div/form/fieldset[3]/div/ul[4]/li[2]/span').text
            self.logger.log(message='Successfully scraped contractor_details field.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message='Could not scrape contractor_details field.',
                            category='WARNING', exception=e)

        try:
            self.ca.data['cpv_codes'] = self.driver.find_element(By.ID, 'viewns_Z7_AVEQAI930OBRD02JPMTPG21006_:form1:text_CPV').text
            self.logger.log(message='Successfully scraped cpv_codes field.',
                            category='DEBUG')
        except:
            self.logger.log(message='Could not scrape cpv_codes field.',
                            category='WARNING')

    def parse_contractor_profile(self):
        try:
            WebDriverWait(self.driver, timeout=3).until(
                EC.presence_of_element_located((By.ID, 'viewns_Z7_AVEQAI930GRPE02BR764FO30G0_:perfilComp'))
            )
        except:
            self.parse_contractor_profile_type2()
            return

        street = postcode = town = country = None

        try:
            street = WebDriverWait(self.driver, timeout=5).until(
                EC.presence_of_element_located((By.ID, 'viewns_Z7_AVEQAI930GRPE02BR764FO30G0_:perfilComp:idVia'))
            ).text
            self.logger.log(message='Successfully scraped street in org_address field.',
                            category='DEBUG')
        except:
            self.logger.log(message='Could not scrape street in org_address field.',
                            category='WARNING')

        try:
            postcode = self.driver.find_element(By.ID, 'viewns_Z7_AVEQAI930GRPE02BR764FO30G0_:perfilComp:idCP').text
            self.logger.log(message='Successfully scraped postcode in org_address field.',
                            category='DEBUG')
        except:
            self.logger.log(message='Could not scrape postcode in org_address field.',
                            category='WARNING')

        try:
            town = self.driver.find_element(By.ID, 'viewns_Z7_AVEQAI930GRPE02BR764FO30G0_:perfilComp:idPoblac').text
            self.logger.log(message='Successfully scraped town in org_address field.',
                            category='DEBUG')
        except:
            self.logger.log(message='Could not scrape town in org_address field.',
                            category='WARNING')

        try:
            country = self.driver.find_element(By.ID, 'viewns_Z7_AVEQAI930GRPE02BR764FO30G0_:perfilComp:idPais').text
            self.logger.log(message='Successfully scraped country in org_address field.',
                            category='DEBUG')
        except:
            self.logger.log(message='Could not scrape country in org_address field.',
                            category='WARNING')

        self.ca.data['org_address'] = self.form_address(street, postcode, town, country)

        try:
            self.ca.data['telephone_no'] = self.driver.find_element(By.ID, 'viewns_Z7_AVEQAI930GRPE02BR764FO30G0_:perfilComp:idTlf').text
            self.logger.log(message='Successfully scraped telephone_no field.',
                            category='DEBUG')
        except:
            self.logger.log(message='Could not scrape telephone_no field.',
                            category='WARNING')

        try:
            self.ca.data['fax_number'] = self.driver.find_element(By.ID, 'viewns_Z7_AVEQAI930GRPE02BR764FO30G0_:perfilComp:idFax').text
            self.logger.log(message='Successfully scraped fax_number field.',
                            category='DEBUG')
        except:
            self.logger.log(message='Could not scrape fax_number field.',
                            category='WARNING')

        try:
            self.ca.data['email'] = self.driver.find_element(By.ID, 'viewns_Z7_AVEQAI930GRPE02BR764FO30G0_:perfilComp:idMail').text
            self.logger.log(message='Successfully scraped email field.',
                            category='DEBUG')
        except:
            self.logger.log(message='Could not scrape email field.',
                            category='WARNING')

    def parse_contractor_profile_type2(self):
        try:
            link = WebDriverWait(self.driver, timeout=3).until(
                EC.presence_of_element_located((By.XPATH, '/html/body/app-root/main/ng-component/div[2]/div[1]/p[1]/a'))
            )
            link.click()
        except:
            try:
                # Handling cookie settings
                cookie_modal = WebDriverWait(self.driver, timeout=3).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, 'body > ngb-modal-window > div > div > ngc-cookie-consent-modal'))
                )
                accept_button = cookie_modal.find_element(By.XPATH, '/html/body/ngb-modal-window/div/div/ngc-cookie-consent-modal/div/div/div/button[2]')
                accept_button.click()
                self.logger.log(message='Accepted all cookies',
                                category='DEBUG')
                # Retrying by clicking on link again
                link = WebDriverWait(self.driver, timeout=1).until(
                    EC.presence_of_element_located(
                        (By.XPATH, '/html/body/app-root/main/ng-component/div[2]/div[1]/p[3]/a'))
                )
                link.click()
            except:
                self.ca.data['org_address'] = self.ca.data['telephone_no'] = self.ca.data['email'] = self.ca.data['fax_number'] = 'Refer Documents'
                return

        sections = WebDriverWait(self.driver, timeout=3).until(
            EC.presence_of_all_elements_located((By.XPATH, '/html/body/app-root/main/ng-component/div[2]/div[1]/div/div'))
        )

        for section in sections:
            contents = section.find_elements(By.XPATH, './app-adreca-organ/div/div')
            address_flag = True
            address = []
            for content in contents:
                try:
                    content = GoogleTranslator(source='auto', target='en').translate(content.text)
                    # Considering all the lines before any of the below-mentioned field names to be address
                    for fieldname in ('Telephone', 'Email', 'Web address', 'Fax'):
                        if content.startswith(fieldname):
                            address_flag = False

                    if self.ca.data['org_address'] is None:
                        if address_flag:
                            address.append(content)
                        else:
                            self.ca.data['org_address'] = ', '.join(address)
                            self.logger.log(message='Successfully scraped org_address field.',
                                            category='DEBUG')

                    if self.ca.data['telephone_no'] is None and content.startswith('Telephone'):
                        self.ca.data['telephone_no'] = content.split()[1].strip()
                        self.logger.log(message='Successfully scraped telephone_no field.',
                                        category='DEBUG')

                    if self.ca.data['fax_number'] is None and content.startswith('Fax'):
                        self.ca.data['fax_number'] = content.split()[1].strip()
                        self.logger.log(message='Successfully scraped fax_number field.',
                                        category='DEBUG')

                    if self.ca.data['email'] is None and content.startswith('Email'):
                        self.ca.data['email'] = content.split()[1].strip()
                        self.logger.log(message='Successfully scraped email field.',
                                        category='DEBUG')
                except:
                    pass

    def form_address(self, street, postcode, town, country):
        address = []
        for i in [street, postcode, town, country]:
            if i is not None:
                address.append(i)

        return ', '.join(address)

    def clean_data(self):
        # Cleaning data and additional formatting
        try:
            self.ca.cleanup(filler='', translate_fields=['org_name', 'org_address', 'description', 'cpv_codes', 'title'])
            self.logger.log(message=f'Successfully cleaned and formatted document fields.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(message=f'Error cleaning up the document fields.',
                            category='ERROR', exception=e)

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
