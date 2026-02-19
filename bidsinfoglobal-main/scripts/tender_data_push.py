import requests
import json
import os
import shutil
import time

# Get the current script directory
base_dir = os.path.dirname(os.path.abspath(__file__))

# Base URL for the API
base_url = "https://api.bidsinfoglobal.com"
status_string = "************************************************** {} **************************************************"
input_folder = os.path.abspath(os.path.join(base_dir, "..", "jsonfile"))
archive_folder = "/app/scripts/archive"

def login(email, password):
    """Login to the API and return the token."""
    print(status_string.format("Attempting login..."))
    url = "{}/auth/user-login".format(base_url)
    headers = {
        'Content-Type': 'application/json',
        'Authorization': 'Bearer your_token'
    }
    body_data = {
        "email": email,
        "password": password
    }
    json_data = json.dumps(body_data)
    re = requests.post(url, headers=headers, data=json_data)
    if re.status_code == 201:
        print(status_string.format("Login successful!"))
        token = json.loads(re.text)["result"]["tokens"]
        print(f"Token retrieved: {token}")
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

def preparer_data(file_path):
    """Prepare tender data from JSON file."""
    print(status_string.format(f"Preparing data from file: {file_path}"))
    output_list = []
    try:
        with open(file_path, 'r', encoding='utf-8') as file:
            print(f"Loading JSON data from {file_path}...")
            json_data = json.load(file)

            for row in json_data:
                data = {
                    "title": filter_data(db_column_name="notice_title", json_column_name="notice_title", row_data=row),
                    "telephone": filter_data(db_column_name="telephone", json_column_name="telephone", row_data=row),
                    "contact_person": filter_data(db_column_name="contact_person", json_column_name="contact_person", row_data=row),
                    "authority_name": filter_data(db_column_name="authority_name", json_column_name="authority_name", row_data=row),
                    "tender_no": filter_data(db_column_name="tender_no", json_column_name="tender_no", row_data=row),
                    "tender_type": filter_data(db_column_name="tender_type", json_column_name="tender_type", row_data=row),
                    "tender_competition": filter_data(db_column_name="tender_competition", json_column_name="tender_competition", row_data=row),
                    "description": filter_data(db_column_name="description", json_column_name="description", row_data=row),
                    "estimated_cost": filter_data(db_column_name="estimated_cost", json_column_name="estimated_cost", row_data=row),
                    "published_date": filter_data(db_column_name="published_date", json_column_name="published_date", row_data=row),
                    "closing_date": filter_data(db_column_name="closing_date", json_column_name="closing_date", row_data=row),
                    "sectors": filter_data(db_column_name="sectors", json_column_name="sectors", row_data=row),
                    "cpv_codes": filter_data(db_column_name="cpv_codes", json_column_name="cpv_codes", row_data=row),
                    "fax_number": filter_data(db_column_name="fax_number", json_column_name="fax_number", row_data=row),
                    "emd": str(filter_data(db_column_name="emd", json_column_name="emd", row_data=row)),
                    "documents": filter_data(db_column_name="documents", json_column_name="documents", row_data=row),
                    "regions": filter_data(db_column_name="regions", json_column_name="regions", row_data=row),
                    "funding_agency": filter_data(db_column_name="funding_agency", json_column_name="funding_agency", row_data=row),
                    "address": filter_data(db_column_name="address", json_column_name="address", row_data=row),
                    "country": filter_data(db_column_name="country", json_column_name="country", row_data=row),
                    "script_name": filter_data(db_column_name="script_name", json_column_name="script_name", row_data=row),
                    "by_script": True,
                }

                output_list.append(data)

        print(f"Data preparation completed for {file_path}. Total records: {len(output_list)}")
        return output_list

    except Exception as e:
        print(f"Error loading file {file_path}: {e}")
        return None

def preparer_ca_data(file_path):
    """Prepare contract award data from JSON file."""
    print(status_string.format(f"Preparing contract award data from file: {file_path}"))
    output_list = []
    try:
        with open(file_path, 'r', encoding='utf-8') as file:
            print(f"Loading JSON data from {file_path}...")
            json_data = json.load(file)

            for row in json_data:
                data = {
                    "org_name": filter_data(db_column_name="org_name", json_column_name="org_name",  row_data=row),
                    "title": filter_data(db_column_name="title", json_column_name="title",  row_data=row),
                    "org_address": filter_data(db_column_name="org_address", json_column_name="org_address",  row_data=row),
                    "telephone_no": filter_data(db_column_name="telephone_no", json_column_name="telephone_no",  row_data=row),
                    "fax_number": filter_data(db_column_name="fax_number", json_column_name="fax_number",  row_data=row),
                    "email": filter_data(db_column_name="email", json_column_name="email",  row_data=row),
                    "contact_person": filter_data(db_column_name="contact_person", json_column_name="contact_person",  row_data=row),
                    "document_no": filter_data(db_column_name="document_no", json_column_name="document_no",  row_data=row),
                    "bidding_type": filter_data(db_column_name="bidding_type", json_column_name="bidding_type",  row_data=row),
                    "project_location": filter_data(db_column_name="project_location", json_column_name="project_location",  row_data=row),
                    "contractor_details": filter_data(db_column_name="contractor_details", json_column_name="contractor_details",  row_data=row),
                    "tender_notice_no": filter_data(db_column_name="tender_notice_no", json_column_name="tender_notice_no",  row_data=row),
                    "description": filter_data(db_column_name="description", json_column_name="description",  row_data=row),
                    "cpv_codes": filter_data(db_column_name="cpv_codes", json_column_name="cpv_codes",  row_data=row),
                    "sectors": filter_data(db_column_name="sectors", json_column_name="sectors",  row_data=row),
                    "regions": filter_data(db_column_name="regions", json_column_name="regions",  row_data=row),
                    "funding_agency": filter_data(db_column_name="funding_agency", json_column_name="funding_agency",  row_data=row),
                    "awards_publish_date": filter_data(db_column_name="awards_publish_date", json_column_name="awards_publish_date",  row_data=row),
                    "script_name": filter_data(db_column_name="script_name", json_column_name="script_name",  row_data=row),
                    "is_active": True,
                }

                output_list.append(data)

        print(f"Contract award data preparation completed for {file_path}. Total records: {len(output_list)}")
        return output_list

    except Exception as e:
        print(f"Error loading file {file_path}: {e}")
        return None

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
    json_data = json.dumps(body_data)
    re = requests.post(url, headers=headers, data=json_data)

    if re.status_code == 201 or re.status_code == 200:
        print("Data upload successful!")
        return True
    else:
        print("Data upload failed!")
        print(f"Response: {re.text}")
        return False

def push_ca(token, data):
    """Push contract award data to the API."""
    print(f"Pushing contract awards to the server. Total records: {len(data)}")
    url = "{}/contract-award/multiple".format(base_url)
    headers = {
        'Content-Type': 'application/json',
        'Authorization': 'Bearer {}'.format(token)
    }
    body_data = {
        "contracts": data,
    }
    json_data = json.dumps(body_data)
    re = requests.post(url, headers=headers, data=json_data)
    if re.status_code == 201:
        print("Data upload successful!")
        return True
    else:
        print("Data upload failed!")
        print(f"Response: {re.text}")
        return False

def move_file_to_archive(file_path):
    """Move processed file to the archive folder."""
    try:
        file_name_only = os.path.basename(file_path)  # just the filename
        archive_path = os.path.join(archive_folder, file_name_only)
        shutil.move(file_path, archive_path)
        print(f"Moved file {file_path} to archive.")
    except Exception as e:
        print(f"Error moving file {file_path} to archive: {e}")

def chunk_data(data, chunk_size):
    """Helper function to split the data into chunks of specified size."""
    for i in range(0, len(data), chunk_size):
        yield data[i:i + chunk_size]

def process_json_files(token):
    """Process all JSON files in the input folder."""
    print(status_string.format("Processing JSON files in the input folder"))
    if not os.path.exists(archive_folder):
        os.makedirs(archive_folder)
        print(f"Created archive folder at {archive_folder}")

    for file_name in os.listdir(input_folder):
        print(status_string.format(f"Processing file: {file_name}"))
        if file_name.startswith("TD") and file_name.endswith(".json"):
            file_path = os.path.join(input_folder, file_name)
            data = preparer_data(file_path)

            if data:
                print(f"Total records to process: {len(data)}")
                if len(data) > 10000:
                    print(f"Splitting data into chunks for {file_name}...")
                    for chunk in chunk_data(data, 10000):
                        if push_tenders(token, chunk):
                            print(f"Chunk processed successfully for {file_name}")
                            move_file_to_archive(file_path)
                        time.sleep(5)
                else:
                    if push_tenders(token, data):
                        print(f"All data processed successfully for {file_name}")
                        move_file_to_archive(file_path)
            else:
                print(f"No data found in {file_name}, moving to archive.")
                move_file_to_archive(file_path)

        elif file_name.startswith("CA") and file_name.endswith(".json"):
            file_path = os.path.join(input_folder, file_name)
            data = preparer_ca_data(file_path)

            if data:
                print(f"Total contract awards to process: {len(data)}")
                if len(data) > 10000:
                    print(f"Splitting data into chunks for {file_name}...")
                    for chunk in chunk_data(data, 10000):
                        if push_ca(token, chunk):
                            print(f"Chunk processed successfully for {file_name}")
                            move_file_to_archive(file_path)
                        time.sleep(5)
                else:
                    if push_ca(token, data):
                        print(f"All data processed successfully for {file_name}")
                        move_file_to_archive(file_path)
            else:
                print(f"No data found in {file_name}, moving to archive.")
                move_file_to_archive(file_path)

        time.sleep(2)

# Main Execution
re = login("bidsinfoglobal@gmail.com", "m$8Xz@Kq4YpW")
if re["success"]:
    process_json_files(re["token"])
else:
    print("Login failed. Exiting.")
