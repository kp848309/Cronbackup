"""Utility functions for the bidsinfoglobal system."""


import re
from datetime import date, datetime, timedelta

import pandas as pd
from deep_translator import GoogleTranslator
from dateutil.relativedelta import relativedelta

from selenium import webdriver
from selenium.common.exceptions import TimeoutException, WebDriverException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.webdriver import WebDriver
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.wait import WebDriverWait

from bidsinfoglobal import config

import platform
import tempfile
import os
import sys
import time

# ---------------------Timezone Initialization---------------------

def _init_timezone():
    """
    Initialize system timezone for Python processes.
    This ensures datetime.now() returns time in the correct timezone.
    """
    # Get timezone from environment or config file
    tz_name = os.environ.get('TZ')
    
    if not tz_name:
        # Try reading from system timezone file
        tz_file = '/app/.system_timezone'
        if os.path.exists(tz_file):
            try:
                with open(tz_file, 'r') as f:
                    tz_name = f.read().strip()
            except Exception:
                pass
    
    if not tz_name:
        # Try reading from schedule_config.json
        config_file = '/app/config/schedule_config.json'
        if os.path.exists(config_file):
            try:
                import json
                with open(config_file, 'r') as f:
                    schedule_config = json.load(f)
                    # Get first timezone from config
                    for key, value in schedule_config.items():
                        if isinstance(value, dict) and 'timezone' in value:
                            tz_name = value['timezone']
                            break
            except Exception:
                pass
    
    # Set TZ environment variable if we found a timezone
    if tz_name:
        os.environ['TZ'] = tz_name
        # Call time.tzset() to make Python respect the TZ environment variable
        # This makes datetime.now() return time in the correct timezone
        try:
            time.tzset()
        except AttributeError:
            # tzset() not available on all platforms (e.g., Windows)
            # On Linux/Docker it should be available
            pass

# Initialize timezone when module is imported
_init_timezone()

# ---------------------Datetime Functions---------------------


def get_date(fmt=config.DATE_FORMAT):
    """
    Get the current date in the specified format.

    Args:
        fmt (str): Date format string. Defaults to config.DATE_FORMAT.

    Returns:
        str: Current date as a formatted string.
    """
    return date.today().strftime(fmt)


def get_dwt(fmt=config.DATETIME_FORMAT):
    """
    Get the current date and time in the specified format.
    Uses the system timezone as configured in the environment.

    Args:
        fmt (str): Datetime format string. Defaults to config.DATETIME_FORMAT.

    Returns:
        str: Current date and time as a formatted string.
    """
    return datetime.now().strftime(fmt)


def format_date(date_str: str, fmt_from: str):
    """
    Format a date string from one format to another.

    This function converts a date string from a given format to either
    the DATETIME_FORMAT or DATE_FORMAT specified in the config.

    Args:
        date_str (str): The date string to format.
        fmt_from (str): The format of the input date string.

    Returns:
        str: The formatted date string.

    Note:
        If the input format includes time (%H, %M, or %S), the output will be in DATETIME_FORMAT.
        Otherwise, it will be in DATE_FORMAT.
    """
    if '%H' in fmt_from or '%M' in fmt_from or '%S' in fmt_from:
        # If the input format includes time, use DATETIME_FORMAT
        return datetime.strptime(date_str, fmt_from).strftime(config.DATETIME_FORMAT)
    else:
        # If the input format is date only, use DATE_FORMAT
        return datetime.strptime(date_str, fmt_from).date().strftime(config.DATE_FORMAT)


def is_date_within_threshold(date_str: str, start_days_ago: int = 1, end_days_ago: int = 1):
    """
    Check if a given date is within a specified threshold from today.

    This function determines if a date falls within a range defined by
    'start_days_ago' and 'end_days_ago' from the current date.

    Args:
        date_str (str): The date to check, in either DATETIME_FORMAT or DATE_FORMAT.
        start_days_ago (int, optional): The start of the range (days before today). Defaults to 1.
        end_days_ago (int, optional): The end of the range (days before today). Defaults to 1.

    Returns:
        int: -1 if the date is before the range, 1 if after the range, 0 if within the range.

    Raises:
        ValueError: If end_days_ago is greater than start_days_ago.
    """

    if end_days_ago > start_days_ago:
        raise ValueError("start_days_ago should be greater than or equal to end_days_ago")

    # Try parsing the date string in DATETIME_FORMAT, fallback to DATE_FORMAT
    try:
        date_obj = datetime.strptime(date_str, config.DATETIME_FORMAT).date()
    except:
        date_obj = datetime.strptime(date_str, config.DATE_FORMAT).date()

    # Calculate the date range
    start_days_ago = (datetime.today() - timedelta(days=start_days_ago)).date()
    end_days_ago = (datetime.today() - timedelta(days=end_days_ago)).date()

    # Check if the date is within the range
    if date_obj < start_days_ago:
        return -1  # Before the range
    elif date_obj > end_days_ago:
        return 1  # After the range
    else:
        return 0  # Within the range


def date_after_n_months(n_months: int, date_str: str):
    """
    Calculate the date after adding a given number of months to the provided date.

    This function takes a date string and a number of months to add, and returns the
    resulting date. The date string is first parsed using config.DATETIME_FORMAT.
    If that fails, it falls back to config.DATE_FORMAT. After parsing, the function adds
    the specified number of months to the date and returns the result in config.DATE_FORMAT.

    Args:
        n_months (int): The number of months to add to the given date.
        date_str (str): The input date as a string, which is expected to be in one of the
                        configured formats (`config.DATETIME_FORMAT` or `config.DATE_FORMAT`).

    Returns:
        str: The new date as a string, formatted according to `config.DATE_FORMAT`.

    Raises:
        ValueError: If the input date string cannot be parsed with either `config.DATETIME_FORMAT`
                    or `config.DATE_FORMAT`.
    """
    # Try parsing the date string in DATETIME_FORMAT, fallback to DATE_FORMAT
    try:
        date_obj = datetime.strptime(date_str, config.DATETIME_FORMAT).date()
    except:
        date_obj = datetime.strptime(date_str, config.DATE_FORMAT).date()

    # Adding n_months to the date and returning it in config.DATE_FORMAT
    return (date_obj + relativedelta(months=n_months)).strftime(config.DATE_FORMAT)


# ---------------------WebDriver Functions---------------------


def load_page_by_locator(driver: WebDriver, url: str, locator: tuple = None, timeout_seconds: int = 5, attempts: int = 2):
    """
    Load a web page and wait for a specific element to be present.

    Args:
        driver (WebDriver): Selenium WebDriver instance.
        url (str): URL of the page to load.
        locator (tuple, optional): Locator for the element to wait for. Defaults to None.
        timeout_seconds (int, optional): Timeout in seconds. Defaults to 5.
        attempts (int, optional): Number of attempts to load the page. Defaults to 2.

    Raises:
        TimeoutException: If the page doesn't load within the specified timeout.
    """
    for loop_counter in range(attempts):
        try:
            driver.get(url)
            if locator is not None:
                WebDriverWait(driver, timeout_seconds).until(
                    EC.presence_of_element_located(locator)
                )
            return
        except TimeoutException as e:
            if loop_counter == attempts - 1:
                raise e
            else:
                pass


def load_page(driver: WebDriver, url: str, timeout_seconds: int = 5, attempts: int = 2):
    """
    Load a web page using the given WebDriver.

    This function is a wrapper around load_page_by_locator, simplified for cases
    where no specific locator is needed.

    Args:
        driver (WebDriver): The Selenium WebDriver instance to use.
        url (str): The URL of the page to load.
        timeout_seconds (int, optional): Maximum time to wait for page load. Defaults to 5.

    Returns:
        None

    Raises:
        TimeoutException: If the page doesn't load within the specified timeout.
    """
    return load_page_by_locator(driver, url, None, timeout_seconds, attempts=attempts)


# When running with docker compose uncomment below function
def init_chrome_driver_ubuntu(options_list: list = [], exp_options_dict: dict = {}, translate: bool = False, attempts: int = 3):
    """
    Initialize and return a Chrome WebDriver instance.
    Args:
        options_list (list, optional): Additional command-line options for Chrome.
        exp_options_dict (dict, optional): Experimental options for Chrome.
        translate (bool, optional): Enable automatic translation to English.
        attempts (int, optional): Number of attempts to create the driver.

    Returns:
        WebDriver: Configured Chrome WebDriver instance.

    Raises:
        WebDriverException: If unable to create a WebDriver instance after all attempts.
    """
    user_data_dir = tempfile.mkdtemp(prefix="chrome-user-data-")
    
    for loop_counter in range(attempts):
        try:
            chrome_options = Options()
            chrome_options.add_argument(f"--user-data-dir={user_data_dir}")
            chrome_options.binary_location = "/usr/bin/google-chrome"

            # Required default args
            chrome_options.add_argument("--headless=new")
            chrome_options.add_argument("--no-sandbox")
            chrome_options.add_argument("--disable-dev-shm-usage")

            # Add user-supplied arguments
            for arg in options_list:
                chrome_options.add_argument(arg)

            # Add experimental options
            for key, value in exp_options_dict.items():
                chrome_options.add_experimental_option(key, value)

            # Add translate options
            if translate:
                prefs = {
                    "intl.accept_languages": "en,en_US",
                    "translate_whitelists": {},
                    "translate": {"enabled": "true"}
                }
                chrome_options.add_experimental_option("prefs", prefs)

            # Create and return the driver
            service = Service(executable_path="/usr/bin/chromedriver")
            driver = webdriver.Chrome(service=service, options=chrome_options)
            return driver

        except WebDriverException as e:
            if loop_counter == attempts - 1:
                raise e
            # Optionally log or print the error
            continue

def init_chrome_driver(options_list: list = [], exp_options_dict: dict = {}, translate: bool = False, attempts: int = 3):
    options = Options()
    options.add_argument('--no-sandbox')

    for arg in options_list:
        options.add_argument(arg)

    for key, value in exp_options_dict.items():
        options.add_experimental_option(key, value)

    if translate:
        prefs = {
            "intl.accept_languages": "en,en_US",
            "translate_whitelists": {},
            "translate": {"enabled": "true"}
        }
        options.add_experimental_option("prefs", prefs)

    for loop_counter in range(attempts):
        try:
            # Initialize the driver
            driver = webdriver.Chrome(options=options)
            
            if driver is not None:
                # --- SET TIMEOUT HERE ---
                # This sets the amount of time to wait for a page load to complete
                driver.set_page_load_timeout(200)
                # This sets the amount of time to wait for scripts to finish
                driver.set_script_timeout(200)
                
                return driver
        except WebDriverException as e:
            if loop_counter == attempts - 1:
                raise e
            else:
                pass

# ---------------------Mapping Functions---------------------

region_filepath = config.ASSETS_PATH+'/region_country.csv'
sector_filepath = config.ASSETS_PATH+'/cpvcode_description.csv'


def region_mapping(country=None):
    """
    Map a country to its region.

    Args:
        country (str, optional): Name of the country. Defaults to None.

    Returns:
        str: The region of the country if found, None otherwise.
    """
    if country is not None:
        country = country.lower()
        df = pd.read_csv(region_filepath, encoding='ISO-8859-1')
        try:
            region = df.loc[df['Country'] == country, 'Region'].values[0]
            return region
        except:
            pass
def init_chrome_driver(options_list: list = [], exp_options_dict: dict = {}, translate: bool = False, attempts: int = 3):
    """
    Initialize and return a Chrome WebDriver instance based on the OS (Windows or Ubuntu).

    Args:
        options_list (list, optional): Additional command-line options for Chrome. Defaults to [].
        exp_options_dict (dict, optional): Experimental options for Chrome. Defaults to {}.
        translate (bool, optional): Adds an experimental option to translate the webpage to English. Defaults to False.
        attempts (int, optional): Number of attempts to create the driver. Defaults to 3.

    Returns:
        WebDriver: An instance of Chrome WebDriver if successful.

    Raises:
        WebDriverException: If unable to create a WebDriver instance after all attempts.
    """
    import platform

    os_name = platform.system().lower()
    if os_name == "windows":
        return init_chrome_driver_windows(
            options_list=options_list,
            exp_options_dict=exp_options_dict,
            translate=translate,
            attempts=attempts
        )
    else:
        # Assume Ubuntu/Linux for all non-Windows
        return init_chrome_driver_ubuntu(
            options_list=options_list,
            exp_options_dict=exp_options_dict,
            translate=translate,
            attempts=attempts
        )


# ---------------------Mapping Functions---------------------

region_filepath = config.ASSETS_PATH+'/region_country.csv'
sector_filepath = config.ASSETS_PATH+'/cpvcode_description.csv'


def region_mapping(country=None):
    """
    Map a country to its region.

    Args:
        country (str, optional): Name of the country. Defaults to None.

    Returns:
        str: The region of the country if found, None otherwise.
    """
    if country is not None:
        country = country.lower()
        df = pd.read_csv(region_filepath, encoding='ISO-8859-1')
        try:
            region = df.loc[df['Country'] == country, 'Region'].values[0]
            return region
        except:
            pass


# ---------------------Mapping Functions---------------------

region_filepath = config.ASSETS_PATH+'/region_country.csv'
sector_filepath = config.ASSETS_PATH+'/cpvcode_description.csv'


def region_mapping(country=None):
    """
    Map a country to its region.

    Args:
        country (str, optional): Name of the country. Defaults to None.

    Returns:
        str: The region of the country if found, None otherwise.
    """
    if country is not None:
        country = country.lower()
        df = pd.read_csv(region_filepath, encoding='ISO-8859-1')
        try:
            region = df.loc[df['Country'] == country, 'Region'].values[0]
            return region
        except:
            pass


def sector_mapping(cpv_code=None):
    """
    Check if the given string is a valid email address.

    Args:
        email (str): The email address to validate.

    Returns:
        bool: True if the email is valid, False otherwise.
    """
    if cpv_code is not None:
        df = pd.read_csv(sector_filepath, encoding='ISO-8859-1')
        sector = (df.loc[df['cpv_code'] == cpv_code, 'Description'].values[0]).removesuffix('.')
        return sector


# ---------------------Translation Functions------------------


def split_text(text, max_length):
    """
    Split a given text into chunks based on sentence and paragraph boundaries
    without exceeding the specified maximum length.

    The function ensures that sentences are not split across chunks and preserves
    the newlines (\n) between paragraphs. It handles splitting at sentence-ending
    periods and paragraph breaks.

    Args:
        text (str): The input text to be split.
        max_length (int): The maximum allowed length for each chunk of text.

    Returns:
        list: A list of text chunks, where each chunk does not exceed the max_length.
    """
    chunks = []
    current_chunk = ""

    paragraphs = text.split('\n')

    for para in paragraphs:
        sentences = re.split(r'(?<=\.)', para)
        for sentence in sentences:
            if len(current_chunk) + len(sentence) + 1 <= max_length:
                current_chunk += sentence
            else:
                chunks.append(current_chunk.strip())
                current_chunk = sentence

        if current_chunk:
            chunks.append(current_chunk.strip())
            current_chunk = ""

    return chunks


def translate_large_text(text, source_lang='auto', target_lang='en', max_length=4999):
    """
    Translate a large block of text by breaking it into chunks to comply with API limits,
    ensuring that sentences and paragraphs remain intact.

    The function splits the input text using the `split_text` function, then translates
    each chunk using the GoogleTranslator from the deep_translator package. Finally,
    the translated chunks are combined into a single translated text.

    Args:
        text (str): The text to be translated.
        source_lang (str, optional): The source language for translation. Defaults to 'auto'.
        target_lang (str, optional): The target language for translation. Defaults to 'en'.
        max_length (int, optional): The maximum length of each chunk to avoid exceeding API limits. Defaults to 4999.

    Returns:
        str: The translated version of the input text.
    """
    chunks = split_text(text, max_length)
    translated_chunks = []

    for chunk in chunks:
        translated_text = GoogleTranslator(source=source_lang, target=target_lang).translate(chunk)
        translated_chunks.append(translated_text)

    return '\n'.join(translated_chunks)


# ---------------------Validity Functions---------------------


def is_valid_email(email: str):
    """
    Check if the given string is a valid email address.

    Args:
        email (str): The email address to validate.

    Returns:
        bool: True if the email is valid, False otherwise.
    """
    return bool(re.search(r'[a-zA-Z0-9_.]+@[a-zA-Z]+\.[a-zA-Z]+', email))

def normalize_inr(value: str) -> str:
    """
    Ensures that the given value has 'INR ' prefix.
    - Removes ₹ and commas.
    - Normalizes any lowercase 'inr' to 'INR'.
    - Returns None if value is empty.
    """
    if not value:
        return None

    value = value.replace("₹", "").replace(",", "").strip()

    if value.lower().startswith("inr"):
        return f"INR {value[3:].strip()}"
    return f"INR {value}"
