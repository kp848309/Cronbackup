"""Module for saving data to database in the bidsinfoglobal system."""

from bidsinfoglobal import functions as fn, bigclass as bc, config, data_push_database as dpd
# from bidsinfoglobal.data_push_database import push_direct_tenders,login

class DataSaver:
    """
    A class for saving data to database in the bidsinfoglobal system.

    This class manages the storage of data by pushing it directly to the database.

    Attributes:
        filename (str): The base filename for the output files, generated from the script name and the current date and time.
        fields (list): The list of fields to be included in the database output.
        token (str): Authentication token for database access.
    """
    def __init__(self, script_name, chunk_size=50, fields: list = config.TD_FIELDS):
        """
        Initialize the DataSaver object.

        Args:
            script_name (str): The name of the script, used to generate the output filenames.
            chunk_size (int): Not used anymore, kept for compatibility.
            fields (list): The fields to be included in the database output (default is config.TD_FIELDS).
        """
        self.filename = script_name + '_' + fn.get_dwt('%Y-%m-%d-%H-%M-%S')
        self.fields = fields

        login_result = dpd.login()
        self.token = login_result["token"]
        print("token is ", self.token)

    def update(self, data):
        """
        Push tender data directly to the database.

        This method pushes the provided data directly to the database without
        storing it in local files.

        Args:
            data (dict): A dictionary representing a single record to be saved.
        """
        data = [data.copy()]  # Wrap in a list to match the expected format for push_tenders
        # print("Data received for saving:", data)
        dpd.push_direct_tenders(self.token, data)
        print("Tender Data pushed successfully to the database!")

    def update_ca(self, data):
        """
        Push contract award data directly to the database.

        This method pushes the provided data directly to the database without
        storing it in local files.

        Args:
            data (dict): A dictionary representing a single record to be saved.
        """
        data = [data.copy()]  # Wrap in a list to match the expected format for push_tenders
        # print("Data received for saving:", data)
        dpd.push_direct_ca(self.token, data)
        print("Contract Award Data pushed successfully to the database!")

    def save_to_json(self):
        """
        This method is no longer used as data is pushed directly to database.
        Kept for compatibility but does nothing.
        """
        return

    def save_to_csv(self):
        """
        This method is no longer used as data is pushed directly to database.
        Kept for compatibility but does nothing.
        """
        return