import requests
import json
import os
import shutil
import time
from datetime import datetime, timedelta

# Get the current script directory
base_dir = os.path.dirname(os.path.abspath(__file__))

# Base URL for the API
base_url = "https://api.bidsinfoglobal.com"
status_string = "************************************************** {} **************************************************"
# input_folder = os.path.abspath(os.path.join(base_dir, "..", "jsonfile"))
# archive_folder = "/app/scripts/archive"

# Token cache file path
TOKEN_CACHE_FILE = os.path.join(base_dir, ".token_cache.json")
TOKEN_EXPIRY_HOURS = 12  # Assume token expires after 12 hours

def load_cached_token():
    """Load token from cache file if it exists and is valid."""
    try:
        if os.path.exists(TOKEN_CACHE_FILE):
            with open(TOKEN_CACHE_FILE, 'r') as f:
                cache_data = json.load(f)
                token = cache_data.get('token')
                timestamp = cache_data.get('timestamp')
                
                if token and timestamp:
                    # Check if token is still valid (not expired)
                    cache_time = datetime.fromisoformat(timestamp)
                    current_time = datetime.now()
                    time_diff = current_time - cache_time
                    
                    if time_diff < timedelta(hours=TOKEN_EXPIRY_HOURS):
                        print(status_string.format("Using cached token"))
                        print(f"Token cached at: {timestamp}, still valid for {TOKEN_EXPIRY_HOURS - time_diff.total_seconds()/3600:.2f} hours")
                        return token
                    else:
                        print(status_string.format("Cached token expired"))
        return None
    except Exception as e:
        print(f"Error loading cached token: {e}")
        return None

def save_token_to_cache(token):
    """Save token to cache file with current timestamp."""
    try:
        cache_data = {
            'token': token,
            'timestamp': datetime.now().isoformat()
        }
        with open(TOKEN_CACHE_FILE, 'w') as f:
            json.dump(cache_data, f)
        print(f"Token cached successfully at {cache_data['timestamp']}")
    except Exception as e:
        print(f"Error saving token to cache: {e}")

def clear_token_cache():
    """Clear the token cache file. Useful for forcing a fresh login."""
    try:
        if os.path.exists(TOKEN_CACHE_FILE):
            os.remove(TOKEN_CACHE_FILE)
            print(status_string.format("Token cache cleared"))
            return True
        return False
    except Exception as e:
        print(f"Error clearing token cache: {e}")
        return False

def login(email=None, password=None, force_refresh=False):
    """Login to the API and return the token.
    
    Args:
        email: Email for login (optional, uses default if not provided)
        password: Password for login (optional, uses default if not provided)
        force_refresh: If True, bypass cache and get a new token from API
        
    Returns:
        dict: {'success': bool, 'token': str}
    """
    # Check for cached token first unless force_refresh is True
    if not force_refresh:
        cached_token = load_cached_token()
        if cached_token:
            return {'success': True, "token": cached_token}
    
    # If no cached token or force_refresh, call the API
    print(status_string.format("Attempting login..."))
    url = "{}/auth/user-login".format(base_url)
    headers = {
        'Content-Type': 'application/json',
        'Authorization': 'Bearer your_token'
    }
    body_data = {
        "email": "bidsinfoglobal@gmail.com",
        "password": "m$8Xz@Kq4YpW"
    }
    json_data = json.dumps(body_data)
    re = requests.post(url, headers=headers, data=json_data)
    if re.status_code == 201:
        print(status_string.format("Login successful!"))
        token = json.loads(re.text)["result"]["tokens"]
        print(f"Token retrieved: {token}")
        
        # Cache the new token
        save_token_to_cache(token)
        
        return {'success': True, "token": token}
    else:
        print(status_string.format("Login failed!"))
        print(f"Error: {re.text}")
        return {'success': False, "token": ""}

def filter_data(db_column_name, json_column_name, row_data):
    """Filter and clean data for a given JSON column."""
    data = row_data.get(json_column_name, "")
    if json_column_name == "notice_title" and not data:
        data = row_data.get("tender_title", "")
    if data == "" or data == "null" or data is None:
        if json_column_name in ["published_date", "closing_date"]:
            return ""
        return "-"
    return data

# def preparer_data(file_path):
#     """Prepare tender data from JSON file."""
#     print(status_string.format(f"Preparing data from file: {file_path}"))
#     output_list = []
#     try:
#         with open(file_path, 'r', encoding='utf-8') as file:
#             print(f"Loading JSON data from {file_path}...")
#             json_data = json.load(file)

#             for row in json_data:
#                 data = {
#                     "title": filter_data(db_column_name="notice_title", json_column_name="notice_title", row_data=row),
#                     "telephone": filter_data(db_column_name="telephone", json_column_name="telephone", row_data=row),
#                     "contact_person": filter_data(db_column_name="contact_person", json_column_name="contact_person", row_data=row),
#                     "authority_name": filter_data(db_column_name="authority_name", json_column_name="authority_name", row_data=row),
#                     "tender_no": filter_data(db_column_name="tender_no", json_column_name="tender_no", row_data=row),
#                     "tender_type": filter_data(db_column_name="tender_type", json_column_name="tender_type", row_data=row),
#                     "tender_competition": filter_data(db_column_name="tender_competition", json_column_name="tender_competition", row_data=row),
#                     "description": filter_data(db_column_name="description", json_column_name="description", row_data=row),
#                     "estimated_cost": filter_data(db_column_name="estimated_cost", json_column_name="estimated_cost", row_data=row),
#                     "published_date": filter_data(db_column_name="published_date", json_column_name="published_date", row_data=row),
#                     "closing_date": filter_data(db_column_name="closing_date", json_column_name="closing_date", row_data=row),
#                     "sectors": filter_data(db_column_name="sectors", json_column_name="sectors", row_data=row),
#                     "cpv_codes": filter_data(db_column_name="cpv_codes", json_column_name="cpv_codes", row_data=row),
#                     "fax_number": filter_data(db_column_name="fax_number", json_column_name="fax_number", row_data=row),
#                     "emd": str(filter_data(db_column_name="emd", json_column_name="emd", row_data=row)),
#                     "documents": filter_data(db_column_name="documents", json_column_name="documents", row_data=row),
#                     "regions": filter_data(db_column_name="regions", json_column_name="regions", row_data=row),
#                     "funding_agency": filter_data(db_column_name="funding_agency", json_column_name="funding_agency", row_data=row),
#                     "address": filter_data(db_column_name="address", json_column_name="address", row_data=row),
#                     "country": filter_data(db_column_name="country", json_column_name="country", row_data=row),
#                     "script_name": filter_data(db_column_name="script_name", json_column_name="script_name", row_data=row),
#                     "by_script": True,
#                 }

#                 output_list.append(data)

#         print(f"Data preparation completed for {file_path}. Total records: {len(output_list)}")
#         return output_list

#     except Exception as e:
#         print(f"Error loading file {file_path}: {e}")
#         return None

# def preparer_ca_data(file_path):
#     """Prepare contract award data from JSON file."""
#     print(status_string.format(f"Preparing contract award data from file: {file_path}"))
#     output_list = []
#     try:
#         with open(file_path, 'r', encoding='utf-8') as file:
#             print(f"Loading JSON data from {file_path}...")
#             json_data = json.load(file)

#             for row in json_data:
#                 data = {
#                     "org_name": filter_data(db_column_name="org_name", json_column_name="org_name",  row_data=row),
#                     "title": filter_data(db_column_name="title", json_column_name="title",  row_data=row),
#                     "org_address": filter_data(db_column_name="org_address", json_column_name="org_address",  row_data=row),
#                     "telephone_no": filter_data(db_column_name="telephone_no", json_column_name="telephone_no",  row_data=row),
#                     "fax_number": filter_data(db_column_name="fax_number", json_column_name="fax_number",  row_data=row),
#                     "email": filter_data(db_column_name="email", json_column_name="email",  row_data=row),
#                     "contact_person": filter_data(db_column_name="contact_person", json_column_name="contact_person",  row_data=row),
#                     "document_no": filter_data(db_column_name="document_no", json_column_name="document_no",  row_data=row),
#                     "bidding_type": filter_data(db_column_name="bidding_type", json_column_name="bidding_type",  row_data=row),
#                     "project_location": filter_data(db_column_name="project_location", json_column_name="project_location",  row_data=row),
#                     "contractor_details": filter_data(db_column_name="contractor_details", json_column_name="contractor_details",  row_data=row),
#                     "tender_notice_no": filter_data(db_column_name="tender_notice_no", json_column_name="tender_notice_no",  row_data=row),
#                     "description": filter_data(db_column_name="description", json_column_name="description",  row_data=row),
#                     "cpv_codes": filter_data(db_column_name="cpv_codes", json_column_name="cpv_codes",  row_data=row),
#                     "sectors": filter_data(db_column_name="sectors", json_column_name="sectors",  row_data=row),
#                     "regions": filter_data(db_column_name="regions", json_column_name="regions",  row_data=row),
#                     "funding_agency": filter_data(db_column_name="funding_agency", json_column_name="funding_agency",  row_data=row),
#                     "awards_publish_date": filter_data(db_column_name="awards_publish_date", json_column_name="awards_publish_date",  row_data=row),
#                     "script_name": filter_data(db_column_name="script_name", json_column_name="script_name",  row_data=row),
#                     "is_active": True,
#                 }

#                 output_list.append(data)

#         print(f"Contract award data preparation completed for {file_path}. Total records: {len(output_list)}")
#         return output_list

#     except Exception as e:
#         print(f"Error loading file {file_path}: {e}")
#         return None

def push_tenders(token, data):
    """Push tender data to the API."""
    print(f"Pushing tenders to the server. Total records: {len(data)}")
    url = "{}/tenders/multiple".format(base_url)
    headers = {
        'Content-Type': 'application/json',
        'Authorization': 'Bearer {}'.format(token)
    }
    body_data = {
        "tenders": data,
    }
    print("Payload being sent:" )
    print(body_data)
    print("--------------------------------")
    json_data = json.dumps(body_data)
    re = requests.post(url, headers=headers, data=json_data)

    if re.status_code == 201 or re.status_code == 200:
        print("Data upload successful!")
        return True
    elif re.status_code == 401:
        print("Token expired or invalid (401 Unauthorized). Clearing token cache.")
        clear_token_cache()
        print(f"Response: {re.text}")
        return False
    else:
        print("Data upload failed!")
        print(f"Response: {re.text}")
        return False

# def push_ca(token, data):
#     """Push contract award data to the API."""
#     print(f"Pushing contract awards to the server. Total records: {len(data)}")
#     url = "{}/contract-award/multiple".format(base_url)
#     headers = {
#         'Content-Type': 'application/json',
#         'Authorization': 'Bearer {}'.format(token)
#     }
#     body_data = {
#         "contracts": data,
#     }
#     json_data = json.dumps(body_data)
#     re = requests.post(url, headers=headers, data=json_data)
#     if re.status_code == 201:
#         print("Data upload successful!")
#         return True
#     else:
#         print("Data upload failed!")
#         print(f"Response: {re.text}")
#         return False

def push_ca(token, data):
    """Push contract award data to the API."""
    print(f"Pushing contract awards to the server. Total records: {len(data)}")
    url = "{}/contract-award/multiple".format(base_url)
    headers = {
        'Content-Type': 'application/json',
        'Authorization': f'Bearer {token}'
    }

    # ✅ Send raw list instead of wrapping it in a key
    json_data = json.dumps(data)

    print("Payload being sent:")
    print(json_data)

    re = requests.post(url, headers=headers, data=json_data)

    if re.status_code in [200, 201]:
        print("Data upload successful!")
        return True
    elif re.status_code == 401:
        print("Token expired or invalid (401 Unauthorized). Clearing token cache.")
        clear_token_cache()
        print(f"Response: {re.text}")
        return False
    else:
        print("Data upload failed!")
        print(f"Response: {re.text}")
        return False


# def move_file_to_archive(file_path):
#     """Move processed file to the archive folder."""
#     try:
#         file_name_only = os.path.basename(file_path)  # just the filename
#         archive_path = os.path.join(archive_folder, file_name_only)
#         shutil.move(file_path, archive_path)
#         print(f"Moved file {file_path} to archive.")
#     except Exception as e:
#         print(f"Error moving file {file_path} to archive: {e}")

# def chunk_data(data, chunk_size):
#     """Helper function to split the data into chunks of specified size."""
#     for i in range(0, len(data), chunk_size):
#         yield data[i:i + chunk_size]

# def process_json_files(token):
#     """Process all JSON files in the input folder."""
#     print(status_string.format("Processing JSON files in the input folder"))
#     if not os.path.exists(archive_folder):
#         os.makedirs(archive_folder)
#         print(f"Created archive folder at {archive_folder}")

#     for file_name in os.listdir(input_folder):
#         print(status_string.format(f"Processing file: {file_name}"))
#         if file_name.startswith("TD") and file_name.endswith(".json"):
#             file_path = os.path.join(input_folder, file_name)
#             data = preparer_data(file_path)

#             if data:
#                 print(f"Total records to process: {len(data)}")
#                 if len(data) > 10000:
#                     print(f"Splitting data into chunks for {file_name}...")
#                     for chunk in chunk_data(data, 10000):
#                         if push_tenders(token, chunk):
#                             print(f"Chunk processed successfully for {file_name}")
#                             move_file_to_archive(file_path)
#                         time.sleep(5)
#                 else:
#                     if push_tenders(token, data):
#                         print(f"All data processed successfully for {file_name}")
#                         move_file_to_archive(file_path)
#             else:
#                 print(f"No data found in {file_name}, moving to archive.")
#                 move_file_to_archive(file_path)

#         elif file_name.startswith("CA") and file_name.endswith(".json"):
#             file_path = os.path.join(input_folder, file_name)
#             data = preparer_ca_data(file_path)

#             if data:
#                 print(f"Total contract awards to process: {len(data)}")
#                 if len(data) > 10000:
#                     print(f"Splitting data into chunks for {file_name}...")
#                     for chunk in chunk_data(data, 10000):
#                         if push_ca(token, chunk):
#                             print(f"Chunk processed successfully for {file_name}")
#                             move_file_to_archive(file_path)
#                         time.sleep(5)
#                 else:
#                     if push_ca(token, data):
#                         print(f"All data processed successfully for {file_name}")
#                         move_file_to_archive(file_path)
#             else:
#                 print(f"No data found in {file_name}, moving to archive.")
#                 move_file_to_archive(file_path)

#         time.sleep(2)

# # Main Execution
# re = login("bidsinfoglobal@gmail.com", "m$8Xz@Kq4YpW")
# if re["success"]:
#     process_json_files(re["token"])
# else:
#     print("Login failed. Exiting.")



def push_direct_tenders(token, raw_data_list):
    """Directly push a list of tender dictionaries into the database."""
    print(status_string.format("Preparing and pushing direct data input..."))

    def prepare_single_record(row):
        return {
            "authority_name": filter_data("authority_name", "authority_name", row),
            "address": filter_data("address", "address", row),
            "state": filter_data("state", "state", row),
            "telephone": filter_data("telephone", "telephone", row),
            "fax_number": filter_data("fax_number", "fax_number", row),
            "email": filter_data("email", "email", row),
            "contact_person": filter_data("contact_person", "contact_person", row),
            "description": filter_data("description", "description", row),
            "tender_type": filter_data("tender_type", "tender_type", row),
            "tender_no": filter_data("tender_no", "tender_no", row),
            "tender_competition": filter_data("tender_competition", "tender_competition", row),
            "original_published_date": filter_data("original_published_date", "original_published_date", row),
            "published_date": filter_data("published_date", "published_date", row),
            "closing_date": filter_data("closing_date", "closing_date", row),
            "country": filter_data("country", "country", row),
            "emd": str(filter_data("emd", "emd", row)),
            "estimated_cost": filter_data("estimated_cost", "estimated_cost", row),
            "documents": filter_data("documents", "documents", row),
            "sectors": filter_data("sectors", "sectors", row),
            "regions": filter_data("regions", "regions", row),
            "cpv_codes": filter_data("cpv_codes", "cpv_codes", row),
            "funding_agency": filter_data("funding_agency", "funding_agency", row),
            "title": filter_data("tender_title", "tender_title", row),
            "script_name": filter_data("script_name", "script_name", row),
        }

    # Prepare the list of records
    data = [prepare_single_record(row) for row in raw_data_list]

    # Push the data using the same API endpoint
    if data:
        print(f"Pushing {len(data)} tender record(s)...")
        return push_tenders(token, data)
    else:
        print("No valid data to push.")
        return False


raw_data = [{'authority_name': 'Mayor of Douala III', 'address': 'LITTORAL, Country : Cameroon', 'telephone': 'Refer Documents', 'fax_number': 'Refer Documents', 'email': 'Refer Documents', 'contact_person': 'Refer Documents', 'big_ref_no': None, 'description': 'The mayor of the town of Douala 3rd, a contracting authority, launches on behalf of the municipality of Douala 3rd, a national tender open in emergency procedure, for the 1000 ml extension of the Camwater network to the Bwang Bakoko district in the commune of Douala 3rd, department of Wouri, Litoon region.', 'tender_type': 'Live', 'tender_no': 'Refer Documents', 'tender_competition': 'Not-Specified', 'original_published_date': '2025/07/03', 'closing_date': '2025/07/24', 'country': 'Cameroon', 'emd': 'Refer Documents', 'estimated_cost': '50000000FCFA', 'documents': 'https://www.armp.cm/details?type_publication=AO&id_publication=56775', 'sectors': None, 'regions': 'Central Africa, Africa', 'cpv_codes': None, 'funding_agency': 'Self-Funded', 'tender_title': 'National tender notice open in emergency procedure n ° 006/AONO/CAD3/CIPM/2025 of June 18, 2025 for 1,000 ml extension of the Camwater network in the Bwang Bakoko district in the Douala 3rd arrondissement, DEPARTMENT OF WOURI, Littoral Region\nSource of financing\nPublic investment budget (BIP)', 'published_date': '2025/07/03 17:26:31', 'script_name': 'TD_Armp_CM', 'uid': 'Refer Documents'}]
# Log in

ca_data  =  [{'org_name': 'Transportation and Economic Corridors', 'org_address': None, 'telephone_no': None, 'fax_number': None, 'title': 'TND0023792 - B.F. 73127 & B.F. 73865, Bridge Culvert Replacement and Other Work', 'email': 'Refer Documents', 'contact_person': None, 'big_ref_no': None, 'documents': 'https://purchasing.alberta.ca/posting/AB-2025-04386', 'bidding_type': None, 'project_location': 'Canada', 'contractor_details': None, 'tender_notice_no': 'AB-2025-04386', 'description': None, 'sectors': None, 'regions': 'Northern America, America', 'cpv_codes': None, 'funding_agency': 'Self-Funded', 'original_awards_publish_date': '2025/06/20', 'awards_published_date': None, 'script_name': 'CA_Alberta_Ca', 'uid': 'AB-2025-04386'}]  #'script_name': 'CA_Alberta_Ca', 


def push_direct_ca(token, raw_data_list):
    """Directly push a list of contract award records into the database."""
    print(status_string.format("Preparing and pushing direct CA data..."))

    def prepare_ca_record(row):
        return {
            "org_name": filter_data("org_name", "org_name", row),
            "title": filter_data("title", "title", row),
            "org_address": filter_data("org_address", "org_address", row),
            "telephone_no": filter_data("telephone_no", "telephone_no", row),
            "fax_number": filter_data("fax_number", "fax_number", row),
            "email": filter_data("email", "email", row),
            "contact_person": filter_data("contact_person", "contact_person", row),
            "document_no": filter_data("document_no", "documents", row),  # incoming key is 'documents'
            "bidding_type": filter_data("bidding_type", "bidding_type", row),
            "project_location": filter_data("project_location", "project_location", row),
            "contractor_details": filter_data("contractor_details", "contractor_details", row),
            "tender_notice_no": filter_data("tender_notice_no", "tender_notice_no", row),
            "description": filter_data("description", "description", row),
            "cpv_codes": filter_data("cpv_codes", "cpv_codes", row),
            "sectors": filter_data("sectors", "sectors", row),
            "regions": filter_data("regions", "regions", row),
            "funding_agency": filter_data("funding_agency", "funding_agency", row),
            "awards_publish_date": filter_data("awards_publish_date", "original_awards_publish_date", row),  # mapped correctly
            "script_name": filter_data("script_name", "script_name",  row_data=row),
            "is_active": True,
        }

    try:
        if not isinstance(raw_data_list, list):
            raise ValueError("Provided data is not a list.")

        data = [prepare_ca_record(row) for row in raw_data_list]

        if data:
            print(f"Pushing {len(data)} contract award record(s)...")
            return push_ca(token, data)
        else:
            print("No CA records to push.")
            return False

    except Exception as e:
        print(f"Error preparing CA data: {e}")
        return False



# login_result = login("bidsinfoglobal@gmail.com", "m$8Xz@Kq4YpW")
# if login_result["success"]:
#     token = login_result["token"]
#     push_direct_tenders(token, raw_data)
#     # push_direct_ca(token, ca_data)
# else:
#     print("Login failed.")




# import requests

# token = "your_token_here"
# url = "https://api.bidsinfoglobal.com/tenders"

# headers = {
#     "Authorization": f"Bearer {token}"
# }

# response = requests.get(url, headers=headers)
# print(response.status_code)
# print(response.json())
