from io import BytesIO
import time
import warnings
import logging

import numpy as np
from PIL import Image
import easyocr
import cv2


from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

from bidsinfoglobal import bigclass as bc, functions as fn, output_json as oj, logs, config



from google import genai
import os
import urllib.request
from PIL import Image


GEMINI_API_KEY = 'AIzaSyD4iah6VOBZG4I4evJX1XdLpeJ5bL8iiK0'
START_DAYS_AGO = 1
END_DAYS_AGO = 0


class Scraper:
    def __init__(self):
        self.URL = r"https://eprocure.andamannicobar.gov.in/nicgep/app?page=FrontEndLatestActiveTenders&service=page"
        self.WEB_URL_NAME = "Andamannicobar_Tenders"
        self.EXISTING_DATE_FORMAT = '%d-%m-%Y %H:%M:%S'
        self.total_scraped = 0
        self.pages_parsed = 0  

        # Ignoring all warnings from modules
        warnings.filterwarnings("ignore", category=FutureWarning)

        # Suppress all logs below ERROR level
        logging.basicConfig(level=logging.ERROR)

        self.td = bc.Tenders(self.WEB_URL_NAME)

        self.logger = logs.Logging(self.td.data['script_name'])
        self.json_saver = oj.DataSaver(self.td.data['script_name'], fields=config.TD_FIELDS)

        # Filling in static fields
        self.td.data['country'] = "India"
        self.script_dir = os.path.dirname(os.path.abspath(__file__))  # folder where script is located

        
        self.td.data['telephone'] = self.td.data['fax_number'] = self.td.data['email'] = 'Refer Documents'
        self.td.data['tender_competition'] = 'Domestic Competitive Bidding'
        self.td.data['funding_agency'] = 'Self Funded'
        self.td.data['tender_type'] = 'Live'
        self.td.data['regions'] = "South Asia, SAARC, Asia"
        self.GEMINI_API_KEY = GEMINI_API_KEY
        self.client = genai.Client(api_key=self.GEMINI_API_KEY)

        try:
            self.main()
        except Exception as e:
            self.logger.log(message="Exception while running script.",
                            category='ERROR', exception=e)

        # Save any unsaved data to json
        self.json_saver.save_to_json()

    def main(self):
        # Setting up the chromedriver
        try:
            self.driver = fn.init_chrome_driver(options_list=['--headless', '--disable-gpu',
            '--no-sandbox','--disable-dev-shm-usage']) #
            self.logger.log(message="Initialized chromedriver.",
                            category='INFO')
        except Exception as e:
            self.logger.log(message="Chromedriver could not be initialized. TERMINATING SCRIPT.",
                            category='CRITICAL', exception=e)

        # Loading website
        try:
            fn.load_page(self.driver, url=self.URL)
            self.logger.log(message="Webpage loaded successfully.",
                            category='INFO')
        except Exception as e:
            self.logger.log(message="Page could not be loaded. TERMINATING SCRIPT.",
                            category='CRITICAL', exception=e)

        self.driver.maximize_window()
        if self.enter_captcha():
            self.parse_table()
        time.sleep(5)
        self.driver.quit()

    def extract_characters_from_image(self,image_path):
        """
        Uses the Gemini Pro Vision model to extract 6 characters from an image.

        Args:
            image_path (str): The file path to the image.

        Returns:
            str: The extracted 6-character text, or an error message.
        """
        print("call function extract_characters_from_image and image path is ",image_path)
        # Configure the API key.
        # It's recommended to store your API key as an environment variable for security.
        time.sleep(5)
        try:
            # Open the image file using Pillow.
            # print("Trying to open image")
            image = Image.open(image_path)
            # print("image opened successfully")
            
            # Create a specific prompt to guide the model.
            prompt = "Extract the 6 characters from this image. The characters are digits (0-9) or letters (a-z, A-Z). Give me only the characters, with no extra text or spaces."

            # Send the prompt and the image to the model.
            response = self.client.models.generate_content(
                model='gemini-2.5-flash',
                contents=[prompt, image]
            )
          
                                
            # Return the generated text, stripping any leading/trailing whitespace.        
            print(f"Extracted Text: {response.text.strip()}")
            return response.text.strip()[:6]
            
        except FileNotFoundError:
            print("Image file not found. Please check the file path.")
            return "Error: Image file not found at the specified path."
        except Exception as e:
            # print(f"An error occurred: {e}")
            return f"An error occurred: {e}"

        # --- Example Usage ---

        # # Replace 'your_image.png' with the actual path to your image file.
        # # Make sure the image file is in the same directory as this script, or provide the full path.
        # image_file = "captcha_image_with_white_background.png"

        # # Call the function and print the result.
        # extracted_text = extract_characters_from_image(image_file)
        # return extracted_text


    def enter_captcha(self):
        retries = 200
        downloaded_image_filename = os.path.join(self.script_dir, "captcha_image_original.png")
        final_image_filename = os.path.join(self.script_dir, "captcha_image_with_white_background.png")

        while retries > 0:
            try:
                captcha_image = WebDriverWait(self.driver, timeout=10).until(
                    EC.presence_of_element_located((By.XPATH, "//img[@id='captchaImage']"))
                )

                # Download image
                image_src = captcha_image.get_attribute("src")
                urllib.request.urlretrieve(image_src, downloaded_image_filename)

                # Add white background if transparent
                img = Image.open(downloaded_image_filename)
                if img.mode in ('RGBA', 'LA') or (img.mode == 'P' and 'transparency' in img.info):
                    background = Image.new("RGB", img.size, (255, 255, 255))
                    background.paste(img, (0, 0), img)
                    final_img = background
                else:
                    final_img = img
                final_img.save(final_image_filename)

                if os.path.exists(downloaded_image_filename):
                    os.remove(downloaded_image_filename)

            except Exception as e:
                self.logger.log(message="Error processing captcha image. Retrying...",
                                category='ERROR', exception=e)
                retries -= 1
                time.sleep(1)
                continue

            # Fill captcha
            input_box = WebDriverWait(self.driver, timeout=10).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, 'input#captchaText'))
            )
            captcha = self.extract_characters_from_image(final_image_filename)

            input_box.clear()
            input_box.send_keys(captcha)
            search_box = self.driver.find_element(By.XPATH, "//input[@id='Submit']")
            search_box.click()

            try:
                # Wait for success condition
                WebDriverWait(self.driver, timeout=10).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, 'table#table.list_table'))
                )
                self.logger.log(message='Captcha verification successful.', category='DEBUG')
                return True
            except:
                self.logger.log(message='Captcha verification unsuccessful. Retrying...', category='DEBUG')
                try:
                    self.driver.find_element(By.XPATH, "//button[@id='captcha']").click()
                except:
                    pass  # captcha refresh button not found
                retries -= 1
                time.sleep(6)

        self.logger.log(message="Ran out of retries for detecting captcha. TERMINATING SCRIPT.",
                        category='CRITICAL')
        return False

    def parse_table(self):
        MAX_RETRIES = 3
        row_index = 1
        retries = MAX_RETRIES


        # Parsing through all 10 records in current page
        while row_index <= 10:
            try:
                try:
                    self.td.data['original_published_date'] = self.driver.find_element(By.XPATH,
                                                                              f'/html/body/div/table/tbody/tr[2]/td/table/tbody/tr/td[2]/table/tbody/tr/td/table/tbody/tr/td/table/tbody/tr/td/table/tbody/tr[12]/td/table/tbody/tr[{row_index + 1}]/td[2]').text
                    self.logger.log(
                        message='Successfully scraped original_published_date field. Checking if it is within date threshold',
                        category='DEBUG')
                    self.td.data['original_published_date'] = fn.format_date(
                        self.format_time(self.format_date(self.td.data['original_published_date'].split('-')).split(' ')),
                        self.EXISTING_DATE_FORMAT)

                    # If published date is within threshold, continue scraping, if above threshold, move on to the next one,
                    # and if below threshold, exit script.
                    date_threshold = fn.is_date_within_threshold(self.td.data['original_published_date'],
                                                                 start_days_ago=START_DAYS_AGO,
                                                                 end_days_ago=END_DAYS_AGO)
                    if date_threshold == -1:
                        self.logger.log(message="Date limit exceeded, terminating script", category='INFO')
                        return
                    elif date_threshold == 1:
                        row_index += 1
                        retries = MAX_RETRIES
                        self.logger.log(message="Date limit not reached, skipping data", category='INFO')
                        continue
                except Exception as e:
                    self.logger.log(message='Could not scrape original_published_date field.', category='WARNING',
                                    exception=e)
                    self.td.data['original_published_date'] = None
                doc_link = WebDriverWait(self.driver, timeout=10).until(
                    EC.presence_of_element_located((By.XPATH,
                                                    f'/html/body/div/table/tbody/tr[2]/td/table/tbody/tr/td[2]/table/tbody/tr/td/table/tbody/tr/td/table/tbody/tr/td/table/tbody/tr[12]/td/table/tbody/tr[{row_index + 1}]/td[5]/a'))
                )
                self.logger.log(message=f'Parsing document {row_index} of page {self.pages_parsed + 1} for scraping.',
                                category='DEBUG')

                self.driver.execute_script("arguments[0].scrollIntoView(true);", doc_link)
                time.sleep(1)
                doc_link.click()
                self.parse_doc()

                self.logger.log(message='Going back to the previous page',
                                category='DEBUG')
                try:
                    self.press_active_tenders_button()
                except:
                    if not self.enter_captcha():
                        return

                    # Locating to the current page being scraped
                    for _ in range(self.pages_parsed):
                        self.goto_next_page()

                time.sleep(2)

                row_index += 1
                retries = MAX_RETRIES
            except Exception as e:
                if retries == 0:
                    self.logger.log(
                        message="Ran out of retries. Either there are no more documents to scrape or document isn't loading. TERMINATING SCRIPT.",
                        category='CRITICAL', exception=e)
                    return
                else:
                    self.logger.log(
                        message=f"Error occurred while parsing page {self.pages_parsed + 1}. RETRYING AGAIN",
                        category='ERROR', exception=e)
                    self.press_active_tenders_button()
                    retries -= 1

        # Moving to the next page after page has been parsed
        self.pages_parsed += 1
        self.logger.log(message=f"Pages parsed: {self.pages_parsed}",
                        category='INFO')

        if self.goto_next_page():
            self.parse_table()

    def parse_doc(self):
        # Wait for the page to load
        WebDriverWait(self.driver, 10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, 'td.page_content'))
        )
        self.td.data['documents'] = self.driver.current_url.replace('&session=T','')
        # print('documents url : ',self.td.data['documents'])
        self.logger.log(message='Opened document for scraping all necessary data.', category='DEBUG')
        original_format = True

        # Collecting fields available in the document
        try:
            table = self.driver.find_element(By.XPATH,
                                             '/html/body/div/table/tbody/tr[2]/td/table/tbody/tr/td[2]/table/tbody/tr[4]/td/table[2]/tbody/tr/td/table/tbody/tr[2]/td/table')

            try:
                self.td.data['authority_name'] = table.find_element(By.XPATH, 'tbody/tr[1]/td[2]/b').text
                self.logger.log(message='Successfully scraped authority_name field.', category='DEBUG')
            except Exception as e:
                self.logger.log(message='Could not scrape authority_name field.', category='WARNING', exception=e)
                self.td.data['authority_name'] = None

            try:
                self.td.data['tender_no'] = table.find_element(By.XPATH, 'tbody/tr[3]/td[2]/b').text
                self.logger.log(message='Successfully scraped tender_no field.', category='DEBUG')
            except Exception as e:
                self.logger.log(message='Could not scrape tender_no field.', category='WARNING', exception=e)
                self.td.data['tender_no'] = None

        except Exception as e:
            self.logger.log(message="Exception occurred while identifying the basic details table.", category='WARNING',
                            exception=e)

        # Handling possible exceptions in table format
        try:
            table = self.driver.find_element(By.XPATH,
                                             '/html/body/div/table/tbody/tr[2]/td/table/tbody/tr/td[2]/table/tbody/tr[4]/td/table[2]/tbody/tr/td/table/tbody/tr[9]/td/table/tbody/tr/td[2]/table/tbody/tr[2]/td/table')

            self.logger.log(message='Successfully located EMD Fee Details Table.', category='DEBUG')
        except:
            try:
                table = self.driver.find_element(By.XPATH,
                                                 '/html/body/div/table/tbody/tr[2]/td/table/tbody/tr/td[2]/table/tbody/tr[4]/td/table[2]/tbody/tr/td/table/tbody/tr[9]/td/table/tbody/tr/td/table/tbody/tr[2]/td/table')
            except:
                original_format = False
                try:
                    table = self.driver.find_element(By.XPATH,
                                                     '/html/body/div/table/tbody/tr[2]/td/table/tbody/tr/td[2]/table/tbody/tr[4]/td/table[2]/tbody/tr/td/table/tbody/tr[12]/td/table/tbody/tr/td[2]/table/tbody/tr[2]/td/table')
                except:
                    table = self.driver.find_element(By.XPATH,
                                                     '/html/body/div/table/tbody/tr[2]/td/table/tbody/tr/td[2]/table/tbody/tr[4]/td/table[2]/tbody/tr/td/table/tbody/tr[12]/td/table/tbody/tr/td/table/tbody/tr[2]/td/table')

                self.logger.log(message='Exceptional format encountered', category='WARNING')

        # Scraping EMD Fee Details
        # try:
        #     self.td.data['emd'] = table.find_element(By.XPATH, 'tbody/tr[1]/td[2]').text
        #     self.logger.log(message='Successfully scraped emd field.', category='DEBUG')
        # except:
        #     try:
        #         self.td.data['emd'] = table.find_element(By.XPATH, '/html/body/div/table/tbody/tr[2]/td/table/tbody/tr/td[2]/table/tbody/tr[4]/td/table[2]/tbody/tr/td/table/tbody/tr[12]/td/table/tbody/tr/td[2]/table/tbody/tr[2]/td/table/tbody/tr[1]/td[2]').text
        #     except Exception as e:
        #         self.logger.log(message='Could not scrape emd field.', category='WARNING', exception=e)
        #         self.td.data['emd'] = None
                
        # if self.td.data['emd'] and self.td.data['emd'] == 'NA' or self.td.data['emd'] == '0.00':
        #     self.td.data['emd'] = None
        # else:
        #     self.td.data['emd'] = f"₹{self.td.data['emd']}".strip()
        # print('emd : ',self.td.data['emd'])

        # New code for EMD using Gemini Vision

        try:
            self.td.data['emd'] = table.find_element(
                By.XPATH, 'tbody/tr[1]/td[2]'
            ).text.strip()
            self.logger.log(message='Successfully scraped emd field.', category='DEBUG')

        except Exception:
            try:
                self.td.data['emd'] = table.find_element(
                    By.XPATH,
                    '/html/body/div/table/tbody/tr[2]/td/table/tbody/tr/td[2]/table/tbody/tr[4]/td/table[2]/tbody/tr/td/table/tbody/tr[12]/td/table/tbody/tr/td[2]/table/tbody/tr[2]/td/table/tbody/tr[1]/td[2]'
                ).text.strip()
                self.logger.log(
                    message='Successfully scraped emd field using fallback XPath.',
                    category='DEBUG'
                )

            except Exception as e:
                self.logger.log(
                    message='EMD not found, setting as Refer Documents.',
                    category='WARNING',
                    exception=e
                )
                self.td.data['emd'] = 'Refer Documents'

        # ---------- Normalize Value ----------
        if self.td.data['emd'] in (None, '', 'NA', '0.00'):
            self.td.data['emd'] = 'Refer Documents'
        else:
            self.td.data['emd'] = f"INR {self.td.data['emd']}"

        
        # Scraping fields based on format type
        for i in [14, 17, 23] if original_format else [17, 20, 26]:
            try:
                table = self.driver.find_element(By.XPATH,
                                                 f'/html/body/div/table/tbody/tr[2]/td/table/tbody/tr/td[2]/table/tbody/tr[4]/td/table[2]/tbody/tr/td/table/tbody/tr[{i}]/td/table')

                # Scraping Work Item Details
                if (i == 14 and original_format) or (i == 17 and not original_format):
                    try:
                        self.td.data['tender_title'] = table.find_element(By.XPATH, 'tbody/tr[1]/td[2]/b').text
                        self.logger.log(message='Successfully scraped tender_title field.', category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Could not scrape tender_title field.', category='WARNING', exception=e)
                        self.td.data['tender_title'] = None

                    try:
                        self.td.data['description'] = table.find_element(By.XPATH, 'tbody/tr[2]/td[2]/b').text
                        self.logger.log(message='Successfully scraped description field.', category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Could not scrape description field.', category='WARNING', exception=e)
                        self.td.data['description'] = None

                    # try:
                    #     self.td.data['estimated_cost'] = table.find_element(By.XPATH, 'tbody/tr[5]/td[2]').text
                    #     if self.td.data['estimated_cost'] == 'NA' or self.td.data['estimated_cost'] == '0.00':
                    #         self.td.data['estimated_cost'] = None
                    #     else:   
                    #         self.td.data['estimated_cost'] = f"₹{self.td.data['estimated_cost']}".strip()
                    #     self.logger.log(message='Successfully scraped estimated_cost field.', category='DEBUG')
                    # except Exception as e:
                    #     self.logger.log(message='Could not scrape estimated_cost field.', category='WARNING',
                    #                     exception=e)
                    #     self.td.data['estimated_cost'] = None
                    # print('estimated_cost : ',self.td.data['estimated_cost'])

                    # New code for Estimated Cost using Gemini Vision


                    try:
                        self.td.data['estimated_cost'] = table.find_element(
                            By.XPATH, 'tbody/tr[5]/td[2]'
                        ).text.strip()

                        if self.td.data['estimated_cost'] in ('NA', '0.00', ''):
                            self.td.data['estimated_cost'] = None
                        else:
                            self.td.data['estimated_cost'] = f"INR {self.td.data['estimated_cost']}"

                        self.logger.log(
                            message='Successfully scraped estimated_cost field.',
                            category='DEBUG'
                        )

                    except Exception as e:
                        self.logger.log(
                            message='Estimated cost not found, setting as Refer Documents.',
                            category='WARNING',
                            exception=e
                        )
                        self.td.data['estimated_cost'] = 'Refer Documents'


                # Scraping Critical Dates
                elif (i == 17 and original_format) or (i == 20 and not original_format):
                    try:
                        self.td.data['closing_date'] = table.find_element(By.XPATH, 'tbody/tr[4]/td[4]').text
                        self.logger.log(message='Successfully scraped closing_date field.', category='DEBUG')
                    except Exception as e:
                        self.logger.log(message='Could not scrape closing_date field.', category='WARNING', exception=e)
                        self.td.data['closing_date'] = None

                # Scraping Tender Inviting Authority
                elif (i == 23 and original_format) or (i == 26 and not original_format):
                    try:
                        self.td.data['contact_person'] = table.find_element(By.XPATH, 'tbody/tr[1]/td[2]').text
                        self.logger.log(message='Successfully scraped contact_person field.', category='DEBUG')
                    except:
                        self.logger.log(message='Could not scrape contact_person field. Invalid format encountered',
                                        category='WARNING')
                        self.td.data['contact_person'] = None

                    try:
                        self.td.data['address'] = table.find_element(By.XPATH, 'tbody/tr[2]/td[2]').text
                        self.logger.log(message='Successfully scraped address field.', category='DEBUG')
                    except:
                        self.logger.log(message='Could not scrape address field.', category='WARNING')
                        self.td.data['address'] = None

            except Exception as e:
                self.logger.log(message=f'Error occurred while identifying table.', category='WARNING',
                                exception=e)

        # Handling Exception for Tender Inviting Authority
        if not self.td.data['contact_person']:
            try:
                table = self.driver.find_element(By.XPATH,
                                                 f'/html/body/div/table/tbody/tr[2]/td/table/tbody/tr/td[2]/table/tbody/tr[4]/td/table[2]/tbody/tr/td/table/tbody/tr[26]/td/table')
                try:
                    self.td.data['contact_person'] = table.find_element(By.XPATH, 'tbody/tr[1]/td[2]').text
                    self.logger.log(message='Successfully scraped contact_person field after retrying.',
                                    category='DEBUG')
                except:
                    self.logger.log(message='Could not scrape contact_person field. Invalid format encountered',
                                    category='WARNING')
                    self.td.data['contact_person'] = None

                try:
                    self.td.data['address'] = table.find_element(By.XPATH, 'tbody/tr[2]/td[2]').text
                    self.logger.log(message='Successfully scraped address field after retrying.', category='DEBUG')
                except:
                    self.logger.log(message='Could not scrape address field.', category='WARNING')
                    self.td.data['address'] = None
            except:
                self.logger.log(message='Error occured while identifying Important Names table', category='WARNING')

        if not self.td.data['contact_person']:
            try:
                table = self.driver.find_element(By.XPATH,
                                                 f'/html/body/div/table/tbody/tr[2]/td/table/tbody/tr/td[2]/table/tbody/tr[4]/td/table[2]/tbody/tr/td/table/tbody/tr[29]/td/table')
                try:
                    self.td.data['contact_person'] = table.find_element(By.XPATH, 'tbody/tr[1]/td[2]').text
                    self.logger.log(message='Successfully scraped contact_person field after retrying.',
                                    category='DEBUG')
                except:
                    self.logger.log(message='Could not scrape contact_person field. Invalid format encountered',
                                    category='WARNING')
                    self.td.data['contact_person'] = None

                try:
                    self.td.data['address'] = table.find_element(By.XPATH, 'tbody/tr[2]/td[2]').text
                    self.logger.log(message='Successfully scraped address field after retrying.', category='DEBUG')
                except:
                    self.logger.log(message='Could not scrape address field.', category='WARNING')
                    self.td.data['address'] = None
            except:
                self.logger.log(message='Error occurred while identifying Important Names table', category='WARNING')

        # General data cleaning and processing
        try:
            self.td.cleanup(filler='', translate_fields=[]) #'tender_title','description',"authority_name"
            for key, value in self.td.data.items():
                if value == None and key != 'cpv_codes' and key != 'big_ref_no' and key != 'sectors' and key != 'state':
                    self.td.data[key] = 'Refer Documents'
            
            self.logger.log(message='Successfully cleaned and formatted document fields.',
                                category='DEBUG')
        except Exception as e:
            self.logger.log(message='Error in cleaning up the document fields.',
                            category='ERROR', exception=e)

        # Additional data formatting and cleaning
        try:
            self.td.data['address'] = ('' if self.td.data['address'] is None else self.td.data[
                                                                                      'address'] + ', ') + "Andaman and Nicobar Islands, India"

            self.td.data['closing_date'] = fn.format_date(
                self.format_time(self.format_date(self.td.data['closing_date'].split('-')).split(' ')),
                self.EXISTING_DATE_FORMAT)

            self.td.data['published_date'] = fn.get_dwt()
            self.td.data['state'] = 'Andaman and Nicobar Islands'

            self.logger.log(message='Script specific cleaning and formatting completed.',
                            category='DEBUG')
        except Exception as e:
            self.logger.log(
                message='Error occurred while formatting script. Either field(s) could not be located or inconsistent value was passed',
                category='DEBUG', exception=e)

        # Adding data to data_list
        self.json_saver.update(self.td.data)
        self.logger.log(message='Document data added to data_list.',
                        category='DEBUG')

        self.total_scraped += 1
        self.logger.log(
            message=f"Documents scraped in this session: {self.total_scraped}. Current Page: {self.pages_parsed + 1}",
            category='INFO')

        return 0

    def goto_next_page(self):
        try:
            next_page_button = WebDriverWait(self.driver, timeout=5).until(
                EC.presence_of_element_located((By.ID, 'loadNext'))
            )
        except:
            return False

        self.driver.execute_script("arguments[0].scrollIntoView(true);", next_page_button)
        time.sleep(1)

        next_page_button.click()
        time.sleep(1)

        return True

    def press_active_tenders_button(self):
        active_tenders = WebDriverWait(self.driver, timeout=10).until(
            EC.presence_of_element_located((By.CSS_SELECTOR, 'span#For_0 > span > a[title="Active Tenders"]'))
        )
        active_tenders.click()

    def format_date(self, date_list):
        month_dict = {
            "Jan": "01", "Feb": "02", "Mar": "03", "Apr": "04",
            "May": "05", "Jun": "06", "Jul": "07", "Aug": "08",
            "Sep": "09", "Oct": "10", "Nov": "11", "Dec": "12"
        }
        date_list[1] = month_dict[date_list[1]]
        return '-'.join(date_list)

    def format_time(self, time_list):
        date, time, meridiem = time_list[0], time_list[1], time_list[2]

        hours, minutes = time.split(':')
        hours = int(hours)

        if meridiem == 'PM' and hours != 12:
            hours += 12
        elif meridiem == 'AM' and hours == 12:
            hours = 0

        return f"{date} {hours:02d}:{minutes}:00"


if __name__ == '__main__':
    Scraper()
