"""This module contains classes for handling different types of bid information."""


from datetime import datetime
from pprint import pprint

from deep_translator import GoogleTranslator

from bidsinfoglobal import config
from bidsinfoglobal import functions as fn


class FixedKeysDict(dict):
    """
    A dictionary subclass that restricts modifications to its keys.

    This class prevents the addition or removal of keys after the initial
    creation of the dictionary. It raises a KeyError if an attempt is made
    to add a new key or remove an existing key.

    Attributes:
        dictionary (dict): The initial dictionary passed during instantiation.
    """
    def __init__(self, dictionary):
        """
        Initialize the FixedKeysDict object.

        Args:
            dictionary (dict): The initial dictionary with predefined keys.
        """
        super().__init__(dictionary)

    def __setitem__(self, key, value):
        """
        Set the value for a specified key.

        This method allows setting a value only if the key already exists
        in the dictionary. It raises a KeyError if the key does not exist.

        Args:
            key: The key for which the value is to be set.
            value: The value to set for the specified key.
        """
        if key not in self:
            raise KeyError(f"Cannot add new key: {key}")
        super().__setitem__(key, value)

    def __delitem__(self, key):
        """
        Remove the specified key from the dictionary.

        This method raises a KeyError since keys cannot be removed
        from the FixedKeysDict.

        Args:
            key: The key to be removed from the dictionary.
        """
        raise KeyError(f"Cannot remove key: {key}")


class ContractAwards:
    """
    A class to represent Contract Awards information.

    This class handles the storage and cleanup of contract award data.

    Attributes:
        data (dict): A dictionary to store contract award data.
    """

    def __init__(self, web_url_name):
        """
        Initialize the ContractAwards object.

        Args:
            web_url_name (str): The name of the web URL for the contract award.
        """

        # Initialize data dictionary with None values
        self.data = dict.fromkeys(config.CA_FIELDS, None)
        self.data = FixedKeysDict(self.data)
        self.data['script_name'] = 'CA_' + web_url_name

    def cleanup(self, filler='', translate_fields: list = []):
        """
        Clean up and format the contract award data.

        This method performs various cleanup operations on the data, including:
        - Replacing filler values with None
        - Setting a default funding agency if not provided
        - Converting CPV codes to integer if possible
        - Translating specified fields to English

        Args:
            filler (str): The filler value to be replaced with None.
            translate_fields (list): List of fields to be translated.
        """

        # Replace filler values with None
        for key, value in self.data.items():
            if value == filler:
                self.data[key] = None

        # Set default funding agency if not provided
        if self.data['funding_agency'] is None:
            self.data['funding_agency'] = 'Self-Funded'

        # Convert CPV codes to integer if possible
        if self.data['cpv_codes'] is not None:
            try:
                self.data['cpv_codes'] = int(self.data['cpv_codes'])
            except:
                pass

        # Translating the necessary fields
        translator = GoogleTranslator(source='auto', target='en')
        for field in translate_fields:
            if isinstance(self.data[field], str):
                if len(self.data[field]) < 5000:
                    self.data[field] = translator.translate(self.data[field])
                else:
                    self.data[field] = fn.translate_large_text(self.data[field])


class ProjectInfo:
    """
    A class to represent Project Information.

    This class handles the storage and cleanup of project information data.

    Attributes:
        data (dict): A dictionary to store project information data.
    """
    def __init__(self, web_url_name):
        """
        Initialize the ProjectInfo object.

        Args:
            web_url_name (str): The name of the web URL for the project information.
        """

        # Initialize data dictionary with None values
        self.data = dict.fromkeys(config.PI_FIELDS, None)
        self.data = FixedKeysDict(self.data)
        self.data['script_name'] = 'PI_' + web_url_name

    def cleanup(self, filler='', translate_fields: list = []):
        """
        Clean up and format the project information data.

        This method performs various cleanup operations on the data, including:
        - Replacing filler values with None
        - Formatting project publishing and completion dates
        - Setting a default funding agency if not provided
        - Converting CPV codes to integer if possible
        - Translating specified fields to English

        Args:
            filler (str): The filler value to be replaced with None.
            translate_fields (list): List of fields to be translated.
        """

        # Replace filler values with None
        for key, value in self.data.items():
            if value == filler:
                self.data[key] = None

        # Set default funding agency if not provided to 'Self-Funded'
        if self.data['funding_agency'] is None:
            self.data['funding_agency'] = 'Self-Funded'

        # Convert CPV codes to integer if possible
        if self.data['cpv_codes'] is not None:
            try:
                self.data['cpv_codes'] = int(self.data['cpv_codes'])
            except:
                pass

        # Translating the necessary fields
        translator = GoogleTranslator(source='auto', target='en')
        for field in translate_fields:
            if isinstance(self.data[field], str):
                if len(self.data[field]) < 5000:
                    self.data[field] = translator.translate(self.data[field])
                else:
                    self.data[field] = fn.translate_large_text(self.data[field])


class Tenders:
    """
    A class to represent Tender information.

    This class handles the storage and cleanup of tender data.

    Attributes:
        data (dict): A dictionary to store tender data.
    """
    def __init__(self, web_url_name):
        """
        Initialize the Tenders object.

        Args:
            web_url_name (str): The name of the web URL for the tender.
        """

        # Initialize data dictionary with None values
        self.data = dict.fromkeys(config.TD_FIELDS, None)
        self.data = FixedKeysDict(self.data)
        self.data['script_name'] = 'TD_' + web_url_name

    def cleanup(self, filler='', translate_fields: list = []):
        """
        Clean up and format the tender data.

        This method performs various cleanup operations on the data, including:
        - Replacing filler values with None
        - Validating and cleaning up email
        - Formatting published and closing dates
        - Formatting EMD and estimated cost
        - Setting a default funding agency if not provided
        - Setting tender title if not provided
        - Converting CPV codes to integer if possible
        - Capitalizing country name
        - Mapping regions based on country if not provided
        - Set closing date to 6 months after published date if None
        - Translating specified fields to English

        Args:
            filler (str): The filler value to be replaced with None.
            translate_fields (list): List of fields to be translated.
        """

        # Replace filler values with None
        for key, value in self.data.items():
            if value == filler:
                self.data[key] = None

        # Format EMD (Earnest Money Deposit)
        if type(self.data['emd']) is float:
            self.data['emd'] = float("%.2f" % self.data['emd'])
        elif type(self.data['emd']) is int:
            self.data['emd'] = float(self.data['emd'])

        # Format estimated cost
        if type(self.data['estimated_cost']) is float:
            self.data['estimated_cost'] = float("%.2f" % self.data['estimated_cost'])
        elif type(self.data['estimated_cost']) is int:
            self.data['estimated_cost'] = float(self.data['estimated_cost'])

        # Set default funding agency if not provided
        if self.data['funding_agency'] is None:
            self.data['funding_agency'] = 'Self-Funded'

        # Set tender title if not provided
        if self.data['tender_title'] is None and self.data['description'] is not None:
            self.data['tender_title'] = self.data['description'][:self.data['description'].index('.') + 1]

        # Set UID
        self.data['uid'] = self.data['tender_no']

        # Convert CPV codes to integer if possible
        if self.data['cpv_codes'] is not None:
            try:
                self.data['cpv_codes'] = int(self.data['cpv_codes'])
            except:
                pass

        # Capitalize country name
        if self.data['country'] is not None:
            self.data['country'] = self.data['country'].capitalize()

        # Map regions based on country if not provided
        if self.data['regions'] is None and self.data['country'] is not None:
            try:
                self.data['regions'] = fn.region_mapping(self.data['country'])
            except:
                self.data['regions'] = None

        # Setting closing date to 6 months after published date
        if self.data['closing_date'] is None and self.data['published_date'] is not None:
            self.data['closing_date'] = fn.date_after_n_months(n_months=6, date_str=self.data['published_date'])

        # Translating the necessary fields
        translator = GoogleTranslator(source='auto', target='en')
        for field in translate_fields:
            if isinstance(self.data[field], str):
                if len(self.data[field]) < 5000:
                    self.data[field] = translator.translate(self.data[field])
                else:
                    self.data[field] = fn.translate_large_text(self.data[field])


class Grants:
    """
    A class to represent Grant information.

    This class handles the storage and cleanup of grant data.

    Attributes:
        data (dict): A dictionary to store grant data.
    """
    def __init__(self, web_url_name):
        """
        Initialize the Grants object.

        Args:
            web_url_name (str): The name of the web URL for the grant.
        """

        # Initialize data dictionary with None values
        self.data = dict.fromkeys(config.GR_FIELDS, None)
        self.data = FixedKeysDict(self.data)
        self.data['script_name'] = 'GR_' + web_url_name

    def cleanup(self, filler='', translate_fields: list = []):
        """
        Clean up and format the grant data.

        This method performs various cleanup operations on the data, including:
        - Replacing filler values with None
        - Formatting grant value
        - Formatting deadline and post date
        - Setting a default funding agency if not provided
        - Converting CPV codes to integer if possible
        - Translating specified fields to English

        Args:
            filler (str): The filler value to be replaced with None.
            translate_fields (list): List of fields to be translated.
        """

        # Replace filler values with None
        for key, value in self.data.items():
            if value == filler:
                self.data[key] = None

        # Format grant value
        if type(self.data['value']) is float:
            self.data['value'] = float("%.2f" % self.data['value'])
        elif type(self.data['value']) is int:
            self.data['value'] = float(self.data['value'])

        # Set default funding agency if not provided to 'Self-Funded'
        if self.data['funding_agency'] is None:
            self.data['funding_agency'] = 'Self-Funded'

        # Convert CPV codes to integer if possible
        if self.data['cpv_codes'] is not None:
            try:
                self.data['cpv_codes'] = int(self.data['cpv_codes'])
            except:
                pass

        # Translating the necessary fields
        translator = GoogleTranslator(source='auto', target='en')
        for field in translate_fields:
            if isinstance(self.data[field], str):
                if len(self.data[field]) < 5000:
                    self.data[field] = translator.translate(self.data[field])
                else:
                    self.data[field] = fn.translate_large_text(self.data[field])
