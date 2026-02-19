# <<<<<<< Updated upstream
import time
import warnings
import logging
import html
import json
import csv
import os
import pandas as pd
import re

from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.wait import WebDriverWait
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.keys import Keys
from datetime import date, datetime, timedelta
from bidsinfoglobal import bigclass, functions as fn, output_json, logs, config

# URLs Configuration
TANDER_URL = "https://eprocure.gov.in/cppp/latestactivetendersnew/cpppdata"
GLOBAL_TENDERS_URL = "https://eprocure.gov.in/cppp/globaltenders/cpppdata"
GLOBAL_TENDERS_STATE_URL = "https://eprocure.gov.in/cppp/globaltenders/mmpdata"
HIGHVALUE_TENDERS_URL = "https://eprocure.gov.in/cppp/highvaluetenders/cpppdata"
HIGHVALUE_TENDERS_STATE_URL = "https://eprocure.gov.in/cppp/highvaluetenders/mmpdata"

WEB_URL_NAME = "CentralCppp"
SCRIPT_NAME = "TD_" + WEB_URL_NAME
EXISTING_DATE_FORMAT = "%d-%b-%Y %I:%M %p"
START_DAYS_AGO = 1
END_DAYS_AGO = 0

scrape_complete = False
scrape_retries = 1
date_matched_retry = 100000
global_break = False

logger = logs.Logging(SCRIPT_NAME)

city_state_map = {
    "Visakhapatnam": "Andhra Pradesh",
    "Vijayawada": "Andhra Pradesh",
    "Guntur": "Andhra Pradesh",
    "Nellore": "Andhra Pradesh",
    "Kurnool": "Andhra Pradesh",
    "Tirupati": "Andhra Pradesh",
    "Rajahmundry": "Andhra Pradesh",
    "Kakinada": "Andhra Pradesh",
	"Anakapalli": "Andhra Pradesh",
    "East Godavari": "Andhra Pradesh",
    "West Godavari": "Andhra Pradesh",
    "Kadapa": "Andhra Pradesh",
    "Chittoor": "Andhra Pradesh",
    "Srikakulam": "Andhra Pradesh",
    "Itanagar": "Arunachal Pradesh",
    "Tawang": "Arunachal Pradesh",
    "Ziro": "Arunachal Pradesh",
    "Pasighat": "Arunachal Pradesh",
    "Bomdila": "Arunachal Pradesh",
	"Kameng": "Arunachal Pradesh",
    "Pasighat": "Arunachal Pradesh",
    "Siang": "Arunachal Pradesh",
    "Changlang": "Arunachal Pradesh",
    "Longding": "Arunachal Pradesh",
	"Lohit": "Arunachal Pradesh",
	"Dibang": "Arunachal Pradesh",
	"Papum Pare": "Arunachal Pradesh",
	"Vizag": "Arunachal Pradesh",
    "Guwahati": "Assam",
    "Silchar": "Assam",
    "Dibrugarh": "Assam",
    "Jorhat": "Assam",
    "Tezpur": "Assam",
	"Nagaon": "Assam",
	"Tinsukia": "Assam",
	"Dhubri": "Assam",
	"Kokrajhar": "Assam",
    "Patna": "Bihar",
    "Gaya": "Bihar",
    "Bhagalpur": "Bihar",
    "Muzaffarpur": "Bihar",
    "Darbhanga": "Bihar",
	"Purnia": "Bihar",
    "Munger": "Bihar",
    "Champaran": "Bihar",
    "Buxar": "Bihar",
    "Saran": "Bihar",
	"Gopalganj": "Bihar",
    "Siwan": "Bihar",
    "Samastipur": "Bihar",
    "Begusarai": "Bihar",
    "Sheikhpura": "Bihar",
	"Nawada": "Bihar",
    "Jehanabad": "Bihar",
    "Sitamarhi": "Bihar",
    "Madhubani": "Bihar",
    "Katihar": "Bihar",
	"Jagdishpur": "Bihar",
    "Raipur": "Chhattisgarh",
    "Bhilai": "Chhattisgarh",
    "Bilaspur": "Chhattisgarh",
    "Korba": "Chhattisgarh",
    "Durg": "Chhattisgarh",
	"Bastar": "Chhattisgarh",
    "Surguja": "Chhattisgarh",
	"Raigarh": "Chhattisgarh",
    "Panaji": "Goa",
    "Margao": "Goa",
    "Vasco da Gama": "Goa",
    "Mapusa": "Goa",
    "Madgaon": "Goa",
    "Ahmedabad": "Gujarat",
    "Surat": "Gujarat",
    "Vadodara": "Gujarat",
    "Rajkot": "Gujarat",
    "Bhavnagar": "Gujarat",
    "Jamnagar": "Gujarat",
    "Junagadh": "Gujarat",
    "Gandhinagar": "Gujarat",
	"Anand": "Gujarat",
    "Kheda": "Gujarat",
    "Panchmahal": "Gujarat",
    "Valsad": "Gujarat",
    "Navsari": "Gujarat",
    "Bharuch": "Gujarat",
    "Bhuj": "Gujarat",
    "Mehsana": "Gujarat",
    "Gurugram": "Haryana",
    "Faridabad": "Haryana",
    "Panipat": "Haryana",
    "Ambala": "Haryana",
    "Karnal": "Haryana",
    "Hisar": "Haryana",
	"Rohtak": "Haryana",
    "Panchkula": "Haryana",
    "Kaithal": "Haryana",
    "Jhajjar": "Haryana",
    "Rewari": "Haryana",
    "Sonipat": "Haryana",
	"Kurukshetra": "Haryana",
	"Bhiwani": "Haryana",
    "Shimla": "Himachal Pradesh",
    "Manali": "Himachal Pradesh",
    "Dharamshala": "Himachal Pradesh",
    "Mandi": "Himachal Pradesh",
    "Solan": "Himachal Pradesh",
	"Chamba": "Himachal Pradesh",
    "Kullu": "Himachal Pradesh",
    "Kinnaur": "Himachal Pradesh",
    "Sirmaur": "Himachal Pradesh",
    "Hamirpur": "Himachal Pradesh",
	"Kangra": "Himachal Pradesh",
	"Lahual": "Himachal Pradesh",
	"Spiti": "Himachal Pradesh",
	"Bilaspur": "Himachal Pradesh",
    "Ranchi": "Jharkhand",
    "Jamshedpur": "Jharkhand",
    "Dhanbad": "Jharkhand",
    "Bokaro": "Jharkhand",
    "Deoghar": "Jharkhand",
	"Hazaribagh": "Jharkhand",
    "Giridih": "Jharkhand",
    "Singhbhum": "Jharkhand",
    "Bengaluru": "Karnataka",
    "Bangalore": "Karnataka",
    "Mysuru": "Karnataka",
	"Mysore": "Karnataka",
    "Mangaluru": "Karnataka",
    "Hubballi": "Karnataka",
    "Belagavi": "Karnataka",
    "Shivamogga": "Karnataka",
    "Ballari": "Karnataka",
	"Kannada": "Karnataka",
    "Kalaburagi": "Karnataka",
    "Dharwad": "Karnataka",
    "Udupi": "Karnataka",
    "Kolar": "Karnataka",
    "Chikkamagaluru": "Karnataka",
    "Bidar": "Karnataka",
    "Vijayapura": "Karnataka",
	"BIJAPUR": "Karnataka",
	"Malleshwaram": "Karnataka",
	"Malleshwaram": "Karnataka",
    "Thiruvananthapuram": "Kerala",
    "Kochi": "Kerala",
    "Kozhikode": "Kerala",
    "Thrissur": "Kerala",
    "Kollam": "Kerala",
    "Kannur": "Kerala",
    "Alappuzha": "Kerala",
	"Ernakulam": "Kerala",
    "Idukki": "Kerala",
    "Malappuram": "Kerala",
    "Wayanad": "Kerala",
    "Palakkad": "Kerala",
    "Bhopal": "Madhya Pradesh",
    "Indore": "Madhya Pradesh",
    "Gwalior": "Madhya Pradesh",
    "Jabalpur": "Madhya Pradesh",
    "Ujjain": "Madhya Pradesh",
    "Sagar": "Madhya Pradesh",
    "Rewa": "Madhya Pradesh",
	"Chhindwara": "Madhya Pradesh",
    "Singrauli": "Madhya Pradesh",
    "Sehore": "Madhya Pradesh",
    "Morena": "Madhya Pradesh",
    "Bhind": "Madhya Pradesh",
    "Khandwa": "Madhya Pradesh",
    "Chhatarpur": "Madhya Pradesh",
	"Ratlam": "Madhya Pradesh",
    "Raisen": "Madhya Pradesh",
    "Ashoknagar": "Madhya Pradesh",
    "Shivpuri": "Madhya Pradesh",
    "Barwani": "Madhya Pradesh",
    "Jhabua": "Madhya Pradesh",
    "Khargone": "Madhya Pradesh",
	"Balaghat": "Madhya Pradesh",
    "Katni": "Madhya Pradesh",
    "Narmadapuram": "Madhya Pradesh",
    "Satna": "Madhya Pradesh",
    "Chambal": "Madhya Pradesh",
    "Shahdol": "Madhya Pradesh",
    "Damoh": "Madhya Pradesh",
	"Gadarwara": "Madhya Pradesh",
    "Mumbai": "Maharashtra",
    "Pune": "Maharashtra",
    "Nagpur": "Maharashtra",
    "Nashik": "Maharashtra",
    "Aurangabad": "Maharashtra",
    "Solapur": "Maharashtra",
    "Raigad": "Maharashtra",
    "Amravati": "Maharashtra",
    "Kolhapur": "Maharashtra",
	"Nanded": "Maharashtra",
    "Sangli": "Maharashtra",
    "Satara": "Maharashtra",
    "Akola": "Maharashtra",
    "Buldhana": "Maharashtra",
    "Yavatmal": "Maharashtra",
    "Washim": "Maharashtra",
    "Beed": "Maharashtra",
    "Jalna": "Maharashtra",
	"Osmanabad": "Maharashtra",
    "Latur": "Maharashtra",
    "Parbhani": "Maharashtra",
    "Hingoli": "Maharashtra",
    "Bhandara": "Maharashtra",
    "Chandrapur": "Maharashtra",
    "Gadchiroli": "Maharashtra",
    "Gondia": "Maharashtra",
    "Wardha": "Maharashtra",
	"Ahmednagar": "Maharashtra",
    "Dhule": "Maharashtra",
    "Jalgaon": "Maharashtra",
    "Nandurbar": "Maharashtra",
    "Thane": "Maharashtra",
    "Palghar": "Maharashtra",
    "Ratnagiri": "Maharashtra",
    "Konkan": "Maharashtra",
    "Sindhudurg": "Maharashtra",
	"Mauda": "Maharashtra",
    "Imphal": "Manipur",
    "Churachandpur": "Manipur",
    "Ukhrul": "Manipur",
    "Senapati": "Manipur",
	"Bishnupur": "Manipur",
    "Tamenglong": "Manipur",
    "Thoubal": "Manipur",
    "Chandel": "Manipur",
	"Kamjong": "Manipur",
    "Tengnoupal": "Manipur",
    "Kangpokpi": "Manipur",
    "Shillong": "Meghalaya",
    "Tura": "Meghalaya",
    "Jowai": "Meghalaya",
    "Nongpoh": "Meghalaya",
	"East Khasi": "Meghalaya",
	"West Khasi": "Meghalaya",
    "East Garo": "Meghalaya",
    "West Garo": "Meghalaya",
    "Jaintia": "Meghalaya",
    "Aizawl": "Mizoram",
    "Lunglei": "Mizoram",
    "Champhai": "Mizoram",
    "Serchhip": "Mizoram",
	"Kolasib": "Mizoram",
    "Hnahthial": "Mizoram",
    "Khawzawl": "Mizoram",
    "Saitual": "Mizoram",
	"Lawngtlai": "Mizoram",
    "Kohima": "Nagaland",
    "Dimapur": "Nagaland",
    "Mokokchung": "Nagaland",
    "Tuensang": "Nagaland",
	"Niuland": "Nagaland",
    "Noklak": "Nagaland",
    "Phek": "Nagaland",
    "Shamator": "Nagaland",
    "Bhubaneswar": "Odisha",
    "Cuttack": "Odisha",
    "Rourkela": "Odisha",
    "Sambalpur": "Odisha",
    "Berhampur": "Odisha",
	"Balangir": "Odisha",
    "Balasore": "Odisha",
    "Bhadrak": "Odisha",
    "Debagarh": "Odisha",
    "Dhenkanal": "Odisha",
	"Boudh": "Odisha",
    "Bargarh": "Odisha",
    "Gajapati": "Odisha",
    "Ganjam": "Odisha",
    "Jagatsinghapur": "Odisha",
	"Jajpur": "Odisha",
    "Jharsuguda": "Odisha",
    "Kalahandi": "Odisha",
    "Kandhamal": "Odisha",
    "Kendrapara": "Odisha",
	"Sundargarh": "Odisha",
    "Sambalpur": "Odisha",
    "Puri": "Odisha",
	"Nayagarh": "Odisha",
    "Nabarangpur": "Odisha",
    "Mayurbhanj": "Odisha",
    "Malkangiri": "Odisha",
    "Koraput": "Odisha",
	"Khordha": "Odisha",
    "Kendujhar": "Odisha",
	"Angul": "Odisha",
    "Chandigarh": "Punjab",
    "Amritsar": "Punjab",
    "Ludhiana": "Punjab",
    "Jalandhar": "Punjab",
    "Patiala": "Punjab",
    "Bathinda": "Punjab",
	"Ferozepur": "Punjab",
    "Sangrur": "Punjab",
    "Mohali": "Punjab",
    "Barnala": "Punjab",
	"Bathinda": "Punjab",
    "Faridkot": "Punjab",
    "Fatehgarh Sahib": "Punjab",
    "Firozpur": "Punjab",
    "Fazilka": "Punjab",
    "Gurdaspur": "Punjab",
	"Chandigarh": "Punjab",
    "Hoshiarpur": "Punjab",
    "Kapurthala": "Punjab",
    "Moga": "Punjab",
    "Pathankot": "Punjab",
    "Rupnagar": "Punjab",
	"Nawanshahr": "Punjab",
    "Shaheed Bhagat Singh Nagar": "Punjab",
    "Sri Muktsar Sahib": "Punjab",
    "Malerkotla": "Punjab",
	"Goindwal": "Punjab",
    "Jaipur": "Rajasthan",
    "Jodhpur": "Rajasthan",
    "Udaipur": "Rajasthan",
    "Kota": "Rajasthan",
    "Ajmer": "Rajasthan",
    "Bikaner": "Rajasthan",
    "Alwar": "Rajasthan",
	"Bharatpur": "Rajasthan",
    "Balotra": "Rajasthan",
    "Banswara": "Rajasthan",
    "Barmer": "Rajasthan",
    "Beawar": "Rajasthan",
    "Bhilwara": "Rajasthan",
    "Chittorgarh": "Rajasthan",
	"Hanumangarh": "Rajasthan",
    "Jaisalmer": "Rajasthan",
    "Jhalawar": "Rajasthan",
    "Jhunjhunu": "Rajasthan",
    "Pratapgarh": "Rajasthan",
    "Sawai Madhopur": "Rajasthan",
    "Sirohi": "Rajasthan",
	"Sri Ganganagar": "Rajasthan",
    "Tonk": "Rajasthan",
    "Nagaur": "Rajasthan",
    "Karauli": "Rajasthan",
    "Jalore": "Rajasthan",
    "Gangtok": "Sikkim",
    "Namchi": "Sikkim",
    "Gyalshing": "Sikkim",
    "Mangan": "Sikkim",
	"Pakyong": "Sikkim",
    "Soreng": "Sikkim",
    "Geyzing": "Sikkim",
    "Chennai": "Tamil Nadu",
    "Coimbatore": "Tamil Nadu",
    "Madurai": "Tamil Nadu",
    "Tiruchirappalli": "Tamil Nadu",
	"Trichy": "Tamil Nadu",
    "Salem": "Tamil Nadu",
    "Tirunelveli": "Tamil Nadu",
    "Erode": "Tamil Nadu",
    "Vellore": "Tamil Nadu",
    "Ariyalur": "Tamil Nadu",
    "Chengalpattu": "Tamil Nadu",
    "Cuddalore": "Tamil Nadu",
    "Dindigul": "Tamil Nadu",
    "Kancheepuram": "Tamil Nadu",
    "Nagercoil": "Tamil Nadu",
    "Kanyakumari": "Tamil Nadu",
    "Kallakurichi": "Tamil Nadu",
	"Karur": "Tamil Nadu",
    "Krishnagiri": "Tamil Nadu",
    "Nagapattinam": "Tamil Nadu",
    "Ooty": "Tamil Nadu",
	"Pudukkottai": "Tamil Nadu",
	"Ramanathapuram": "Tamil Nadu",
    "Thanjavur": "Tamil Nadu",
    "Thoothukudi": "Tamil Nadu",
    "Viluppuram": "Tamil Nadu",
	"Ranipet": "Tamil Nadu",
	"Pallikaranai": "Tamil Nadu",
    "Hyderabad": "Telangana",
	"Hyd": "Telangana",
    "Warangal": "Telangana",
    "Nizamabad": "Telangana",
    "Khammam": "Telangana",
    "Karimnagar": "Telangana",
	"Adilabad": "Telangana",
    "Narayanpet": "Telangana",
    "Vikarabad": "Telangana",
    "Mancherial": "Telangana",
    "Peddapalli": "Telangana",
	"Kamareddy": "Telangana",
    "Karimnagar": "Telangana",
    "Sangareddy": "Telangana",
    "Siddipet": "Telangana",
    "Hanumakonda": "Telangana",
	"Kothagudem": "Telangana",
    "Mahabubabad": "Telangana",
    "Nalgonda": "Telangana",
    "Kurnool": "Telangana",
    "Gadwal": "Telangana",
	"Secunderabad": "Telangana",
	"Ramachandrapuram": "Telangana",
	"RC PURAM": "Telangana",
	"Manuguru": "Telangana",
	"Ramagundam": "Telangana",
    "Agartala": "Tripura",
    "Gomati": "Tripura",
    "Kailashahar": "Tripura",
    "Dharmanagar": "Tripura",
	"Sepahijala": "Tripura",
    "Unakoti": "Tripura",
    "Khowai": "Tripura",
    "Dhalai": "Tripura",
	"Bishramganj": "Tripura",
	"Ambassa": "Tripura",
    "Lucknow": "Uttar Pradesh",
    "Kanpur": "Uttar Pradesh",
    "Varanasi": "Uttar Pradesh",
    "Agra": "Uttar Pradesh",
    "Prayagraj": "Uttar Pradesh",
    "Ghaziabad": "Uttar Pradesh",
    "Meerut": "Uttar Pradesh",
    "Noida": "Uttar Pradesh",
	"Lucknow": "Uttar Pradesh",
    "Kanpur": "Uttar Pradesh",
    "Unnao": "Uttar Pradesh",
    "Agra": "Uttar Pradesh",
    "Prayagraj": "Uttar Pradesh",
    "Ghaziabad": "Uttar Pradesh",
    "Meerut": "Uttar Pradesh",
    "Noida": "Uttar Pradesh",
	"Aligarh": "Uttar Pradesh",
    "Akbarpur": "Uttar Pradesh",
    "Amethi": "Uttar Pradesh",
    "Amroha": "Uttar Pradesh",
    "Ayodhya": "Uttar Pradesh",
    "Azamgarh": "Uttar Pradesh",
    "Budaun": "Uttar Pradesh",
    "Baghpat": "Uttar Pradesh",
	"Barabanki": "Uttar Pradesh",
    "Bareilly": "Uttar Pradesh",
    "Bijnor": "Uttar Pradesh",
    "Bulandshahr": "Uttar Pradesh",
    "Chitrakoot": "Uttar Pradesh",
    "Chandauli": "Uttar Pradesh",
    "Deoria": "Uttar Pradesh",
    "Etawah": "Uttar Pradesh",
	"Gautam Buddha Nagar": "Uttar Pradesh",
    "Fatehpur": "Uttar Pradesh",
    "Ghazipur": "Uttar Pradesh",
    "Gorakhpur": "Uttar Pradesh",
	"Gonda": "Uttar Pradesh",
    "Hardoi": "Uttar Pradesh",
    "Hathras": "Uttar Pradesh",
    "Jaunpur": "Uttar Pradesh",
    "Jhansi": "Uttar Pradesh",
    "Kushinagar": "Uttar Pradesh",
    "Kanpur": "Uttar Pradesh",
    "Lakhimpur": "Uttar Pradesh",
	"Mathura": "Uttar Pradesh",
    "Mirzapur": "Uttar Pradesh",
    "Moradabad": "Uttar Pradesh",
    "Pilibhit": "Uttar Pradesh",
    "Muzaffarnagar": "Uttar Pradesh",
    "Saharanpur": "Uttar Pradesh",
    "Shahjahanpur": "Uttar Pradesh",
	"Sitapur": "Uttar Pradesh",
    "Siddharthnagar": "Uttar Pradesh",
	"Rampur": "Uttar Pradesh",
	"Rae Bareli": "Uttar Pradesh",
	"RaeBareli": "Uttar Pradesh",
    "Kannauj": "Uttar Pradesh",
	"Dadri": "Uttar Pradesh",
	"Vidyut Nagar": "Uttar Pradesh",
	"Ambedkarnagar": "Uttar Pradesh",
	"Ambedkar nagar": "Uttar Pradesh",
    "Dehradun": "Uttarakhand",
    "Haridwar": "Uttarakhand",
    "Rishikesh": "Uttarakhand",
    "Haldwani": "Uttarakhand",
    "Nainital": "Uttarakhand",
    "Chamoli": "Uttarakhand",
    "Pauri Garhwal": "Uttarakhand",
    "Rudraprayag": "Uttarakhand",
    "Tehri Garhwal": "Uttarakhand",
    "Uttarkashi": "Uttarakhand",
	"Almora": "Uttarakhand",
    "Bageshwar": "Uttarakhand",
    "Champawat": "Uttarakhand",
    "Pithoragarh": "Uttarakhand",
    "Udham Singh Nagar": "Uttarakhand",
    "Kotdwar": "Uttarakhand",
    "Gopeshwar": "Uttarakhand",
    "Rudrapur": "Uttarakhand",
    "Didihat": "Uttarakhand",
    "Roorkee": "Uttarakhand",
	"Karnaprayag": "Uttarakhand",
    "Thalisain": "Uttarakhand",
    "Mussoorie": "Uttarakhand",
	"Ramnagar": "Uttarakhand",
	"Joshimath": "Uttarakhand",
    "Kolkata": "West Bengal",
    "Howrah": "West Bengal",
    "Durgapur": "West Bengal",
    "Asansol": "West Bengal",
    "Siliguri": "West Bengal",
	"Malda": "West Bengal",
    "Hooghly": "West Bengal",
    "Murshidabad": "West Bengal",
    "Darjeeling": "West Bengal",
    "Cooch Behar": "West Bengal",
	"Parganas": "West Bengal",
    "Jalpaiguri": "West Bengal",
    "Alipurduar": "West Bengal",
    "Birbhum": "West Bengal",
	"Dinajpur": "West Bengal",
    "Bankura": "West Bengal",
    "Medinipur": "West Bengal",
    "Jhargram": "West Bengal",
    "Purulia": "West Bengal",
    "Port Blair": "Andaman and Nicobar Islands",
	"Mayabunder": "Andaman and Nicobar Islands",
	"Nicobar": "Andaman and Nicobar Islands",
	"Malacca": "Andaman and Nicobar Islands",
    "Srivijayapuram": "Andaman and Nicobar Islands",
    "Chandigarh": "Chandigarh",
    "Daman": "Dadra and Nagar Haveli and Daman and Diu",
    "Diu": "Dadra and Nagar Haveli and Daman and Diu",
    "Silvassa": "Dadra and Nagar Haveli and Daman and Diu",
	"Khanvel": "Dadra and Nagar Haveli and Daman and Diu",
    "New Delhi": "Delhi",
    "Old Delhi": "Delhi",
    "Srinagar": "Jammu and Kashmir",
    "Jammu": "Jammu and Kashmir",
    "Anantnag": "Jammu and Kashmir",
    "Baramulla": "Jammu and Kashmir",
	"Kathua": "Jammu and Kashmir",
    "Poonch": "Jammu and Kashmir",
    "Rajouri": "Jammu and Kashmir",
    "Udhampur": "Jammu and Kashmir",
	"Reasi": "Jammu and Kashmir",
    "Ramban": "Jammu and Kashmir",
    "Kishtwar": "Jammu and Kashmir",
    "Pulwama": "Jammu and Kashmir",
	"Kupwara": "Jammu and Kashmir",
    "Shopian": "Jammu and Kashmir",
    "Rajouri": "Jammu and Kashmir",
    "Ganderbal": "Jammu and Kashmir",
	"Bandipora": "Jammu and Kashmir",
    "Budgam": "Jammu and Kashmir",
    "Kulgam": "Jammu and Kashmir",
    "Samba": "Jammu and Kashmir",
    "Leh": "Ladakh",
    "Kargil": "Ladakh",
	"Zanskar": "Ladakh",
    "Drass": "Ladakh",
	"Nubra": "Ladakh",
    "Changthang": "Ladakh",
	"Ladakh": "Ladakh",
    "Kavaratti": "Lakshadweep",
	"Lakshadweep": "Lakshadweep",
    "Puducherry": "Puducherry",
    "Karaikal": "Puducherry",
    "Mahe": "Puducherry",
    "Yanam": "Puducherry"
}

class Scraper:
    def __init__(self):
        self.total_scraped = 0
        self.pages_parsed = 0
        self.logger = logger
        self.current_data_type = "tenders"
        self.threshold = date.today() - timedelta(START_DAYS_AGO)
        self.city_state_map = city_state_map
        self.states = set(city_state_map.values())

        # Ignoring all warnings from modules
        warnings.filterwarnings("ignore", category=FutureWarning)
        logging.basicConfig(level=logging.ERROR)

        self.logger.log(f"Starting data fetching for Central CPPP.", category='INFO')
        self.json_saver = output_json.DataSaver(SCRIPT_NAME, fields=config.TD_FIELDS)

        # Main execution flow - scrape all tender types
        self.scrape_regular_tenders()
        self.scrape_global_tenders()
        self.scrape_highvalue_tenders()

        # Save any unsaved data to json
        self.json_saver.save_to_json()
        self.logger.log(f"All data stored as JSON. TOTAL SCRAPED {self.total_scraped} documents.", category='INFO')

    def find_state_from_address(self,address):
        address_lower = address.lower()

        # Step 1: Direct state match
        for state in self.states:
            if re.search(rf"\b{re.escape(state.lower())}\b", address_lower, re.IGNORECASE):
                return state
        
        # Step 2: City match
        for city, state in self.city_state_map.items():
            if re.search(rf"\b{re.escape(city.lower())}\b", address_lower, re.IGNORECASE):
                return state
    
        return "Refer Documents"
    
    def scrape_regular_tenders(self):
        """Scrape regular tender data"""
        self.current_data_type = "regular_tenders"
        self.logger.log(f"Starting {self.current_data_type} data fetching.", category='INFO')
        self.fatch_data(fatch_url=TANDER_URL, state_find=0)
        self.logger.log(f"Complete fetched and uploaded into json file of TANDER data", category='INFO')
        self.logger.log(message=f"<-------------------->\n\n\n\n", category='INFO')
        time.sleep(2)

    def scrape_global_tenders(self):
        """Scrape global tender data (both central and state)"""
        # Global tenders central
        self.current_data_type = "global_tenders_central"
        self.logger.log(f"Starting {self.current_data_type} data fetching.", category='INFO')
        self.fatch_data(fatch_url=GLOBAL_TENDERS_URL, state_find=0)
        self.logger.log(f"Complete fetched and uploaded into json file of GLOBAL_TENDER data", category='INFO')
        self.logger.log(message=f"<-------------------->\n\n\n\n", category='INFO')

        # Global tenders state
        self.fatch_data(fatch_url=GLOBAL_TENDERS_STATE_URL, state_find=1)
        self.logger.log(f"Complete fetched and uploaded into json file of GLOBAL_STATE_TENDER data", category='INFO')
        self.logger.log(message=f"<-------------------->\n\n\n\n", category='INFO')
        time.sleep(2)

    def scrape_highvalue_tenders(self):
        """Scrape high value tender data (both central and state)"""
        # High value tenders central
        self.current_data_type = "highvalue_tenders_central"
        self.logger.log(f"Starting {self.current_data_type} data fetching.", category='INFO')
        self.fatch_data(fatch_url=HIGHVALUE_TENDERS_URL, state_find=0)
        self.logger.log(f"Complete fetched and uploaded into json file of HIGHVALUE_TENDER data", category='INFO')
        self.logger.log(message=f"<-------------------->\n\n\n\n", category='INFO')

        # High value tenders state
        self.fatch_data(fatch_url=HIGHVALUE_TENDERS_STATE_URL, state_find=1)
        self.logger.log(f"Complete fetched and uploaded into json file of HIGHVALUE_STATE_TENDER data", category='INFO')
        self.logger.log(message=f"<-------------------->\n\n\n\n", category='INFO')
        time.sleep(2)

    def fatch_data(self, fatch_url, state_find=0):
        """Fetch data from pages - exactly like original fatch_data function"""
        try:
            # driver setup
            driver = fn.init_chrome_driver(options_list=['--headless', '--ignore-certificate-errors','--ignore-ssl-errors'])
            driver.maximize_window()
            fn.load_page(driver=driver, url=fatch_url, attempts=5)
        except Exception as e:
            self.logger.log(message=f"url load fail, error: {str(e)}", category='ERROR')
            raise ValueError("URL not fetched")



        # when threshold_matched=True stop fetching data
        threshold_matched = False
        page_count = 1  # change the page number in case script fail and start with diff page no
        
        try:
            while not threshold_matched:
                all_links = WebDriverWait(driver, 10).until(
                    EC.presence_of_all_elements_located((By.XPATH, "//table[@id='table']/tbody//tr"))
                )
            
                # process each link and fetch data
                for link in all_links:
                    # time.sleep(1)  # reduce scraping rate
                    page_url = link.find_element(By.XPATH, "./td[5]/a")
                    # Ctrl + Click (or Command + Click on Mac) to open the link in a new tab
                    ActionChains(driver).key_down(Keys.CONTROL).click(page_url).key_up(Keys.CONTROL).perform()

                    try:
                        if state_find == 1:
                            state = link.find_element(By.XPATH, "./td[6]").text
                        else:
                            state = None
                    except:
                        state = None

                    try:
                        title = link.find_element(By.XPATH, "./td[5]").text
                    except:
                        title = None

                    # Switch to the new tab
                    driver.switch_to.window(driver.window_handles[1])
                    driver.implicitly_wait(5)

                    # captcha - exactly like original
                    if state_find == 0:
                        try:
                            if WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.XPATH, "//img[@title='Image CAPTCHA']"))):
                                captcha_text = WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.XPATH, "//img[@title='Image CAPTCHA']"))).get_attribute('alt')  # captcha text
                                input_captcha = driver.find_element(By.XPATH, "//input[@id='edit-captcha-response']").send_keys(captcha_text)
                                submit = driver.find_element(By.XPATH, "//input[@id='edit-save']").click()
                                time.sleep(2)  # Wait for page to load after captcha
                        except:
                            # No captcha found or error handling captcha
                            pass
                    
                    # Get tender data
                    self.get_tanders_data(driver, state=state, tender_title=title)
                    if (self.tander.data['original_published_date'] is not None and 
                        datetime.strptime(self.tander.data['original_published_date'], '%Y/%m/%d %H:%M:%S').date() < self.threshold):
                        print("date is smaller")
                        print("lesser date found", self.threshold, 'apd is', self.tander.data['original_published_date'])
                        self.logger.log(message=f"Time delta match", category='INFO')
                        self.logger.log(message=f"Tender data fetching complete", category='INFO')
                        # close new tab
                        driver.close()
                        # Switch back to the original tab
                        driver.switch_to.window(driver.window_handles[0])
                        threshold_matched = True
                        break
                    else:
                        # Store the data
                        self.json_saver.update(self.tander.data)
                        self.total_scraped += 1
                        # close new tab
                        driver.close()
                        # Switch back to the original tab
                        driver.switch_to.window(driver.window_handles[0])
                
                if threshold_matched:
                    break
                    
                # next page process
                try:
                    next_page = driver.find_element(By.XPATH, "//div[@align='right']//a[@class='paginate_button'][normalize-space()='Next »']")
                    if next_page:
                        next_page.click()
                        self.logger.log(message=f"Page:{page_count} data fetching complete", category='INFO')
                        page_count += 1
                        time.sleep(2)
                    else:
                        threshold_matched = True
                        # close the driver
                        driver.close()
                except:
                    threshold_matched = True
                    # close the driver
                    driver.quit()

        except Exception as e:
            print(f"error : {e}")
            self.logger.log(message=f"An error occurred: {e}", category='ERROR')
        finally:
            try:
                driver.quit()
            except:
                pass

    def get_tanders_data(self, driver, state=None, tender_title=None):
        """Fetch related tender data - exactly like original get_tanders_data function"""
        time.sleep(0.5)
        print("start fetching inside data")
        
        self.tander = bigclass.Tenders(web_url_name=WEB_URL_NAME)
        self.tander.data['original_published_date'] = datetime.now().strftime('%Y/%m/%d %H:%M:%S')

            # Initializing tender object


        
        try:
            self.tander.data['original_published_date'] = driver.find_element(By.XPATH, "//td[normalize-space()='ePublished Date']/following-sibling::td[2]").text
            self.tander.data['original_published_date'] = fn.format_date(date_str=self.tander.data['original_published_date'], fmt_from=EXISTING_DATE_FORMAT)
            self.logger.log(message='Successfully scraped published_date field.',
                            category='DEBUG')
        except:
            self.logger.log(message=f"original_published_date not found in Date:{self.tander.data['original_published_date']}, Tender No.: {self.tander.data.get('tender_no', 'Unknown')}")
            self.tander.data['original_published_date'] = None
        self.tander.data['published_date'] = datetime.now().strftime('%Y/%m/%d %H:%M:%S')
        try:
            self.tander.data['tender_no'] = driver.find_element(By.XPATH, "//td[normalize-space()='Tender Reference Number']/following-sibling::td[2]").text
            self.logger.log(message='Successfully scraped tender_no field.',category='DEBUG')
        except:
            self.logger.log(message=f"tender_no not found in Date:{self.tander.data['original_published_date']}, Tender No.: {self.tander.data.get('tender_no', 'Unknown')}")
            self.tander.data['tender_no'] = None
        
        try:
            address = driver.find_element(By.XPATH, "//td[normalize-space()='Address']/ancestor::tr/td[3]/div").text
            location = driver.find_element(By.XPATH, "//td[normalize-space()='Location']/following-sibling::td[2]").text
            if state:
                self.tander.data['address'] = address + ', ' + location + ', ' + state
            else:
                self.tander.data['address'] = address + ', ' + location
            self.tander.data['state'] = self.find_state_from_address(self.tander.data['address'])
            self.logger.log(message='Successfully scraped address field.',category='DEBUG')
        except:
            self.logger.log(message=f"address not found in Date:{self.tander.data['original_published_date']}, Tender No.: {self.tander.data.get('tender_no', 'Unknown')}")
            self.tander.data['address'] = None
        print(f"address is {self.tander.data['address']} and state is {self.tander.data['state']}")
        try:
            self.tander.data['authority_name'] = driver.find_element(By.XPATH, "//td[normalize-space()='Organisation Name']/ancestor::tr/td[3]/div").text
            self.logger.log(message='Successfully scraped authority_name field.',category='DEBUG')
        except:
            self.logger.log(message=f"authority_name not found in Date:{self.tander.data['original_published_date']}, Tender No.: {self.tander.data.get('tender_no', 'Unknown')}")
            self.tander.data['authority_name'] = None

        self.tander.data['telephone'] = "Refer Documents"
        self.tander.data['fax_number'] = "Refer Documents"
        self.tander.data['email'] = "Refer Documents"

        try:
            self.tander.data['contact_person'] = driver.find_element(By.XPATH, "//td[normalize-space()='Name']/ancestor::tr/td[3]/div").text
            self.logger.log(message='Successfully scraped contact_person field.',category='DEBUG')
        except:
            self.logger.log(message=f"contact_person not found in Date:{self.tander.data['original_published_date']}, Tender No.: {self.tander.data.get('tender_no', 'Unknown')}")
            self.tander.data['contact_person'] = None

        try:
            self.tander.data['description'] = driver.find_element(By.XPATH, "//td[normalize-space()='Work Description']/following-sibling::td[2]/div").text
            self.logger.log(message='Successfully scraped description field.',category='DEBUG')
        except:
            self.logger.log(message=f"description not found in Date:{self.tander.data['original_published_date']}, Tender No.: {self.tander.data.get('tender_no', 'Unknown')}")
            self.tander.data['description'] = None

        try:
            self.tander.data['tender_title'] = tender_title
            self.logger.log(message='Successfully scraped tender_title field.',category='DEBUG')
        except:
            self.logger.log(message=f"tender_title not found in Date:{self.tander.data['original_published_date']}, Tender No.: {self.tander.data.get('tender_no', 'Unknown')}")
            self.tander.data['tender_title'] = None
        
        self.tander.data['tender_type'] = 'Live'
        self.tander.data['country'] = 'India'
        self.tander.data['regions'] = 'South Asia, Asia'
        self.tander.data['tender_competition'] = 'Not-Specified'

        try:
            emd = driver.find_element(By.XPATH, "//td[contains(normalize-space(),'EMD')]/following-sibling::td[2]").text
            self.tander.data['emd'] = fn.normalize_inr(self.tander.data['emd'] )
            self.tander.data['emd'] = int(emd.replace('₹', '').strip())
            self.logger.log(message='Successfully scraped emd field.',category='DEBUG')
        except:
            self.logger.log(message=f"emd not found in Date:{self.tander.data['original_published_date']}, Tender No.: {self.tander.data.get('tender_no', 'Unknown')}")
            self.tander.data['emd'] = None
        
        self.tander.data['estimated_cost'] = "Refer Documents"

        try:
            self.tander.data['documents'] = driver.find_element(By.XPATH, "//td[normalize-space()='Tender Document']/following-sibling::td[2]//a").get_attribute("href")
        except:
            self.logger.log(message=f"documents not found in Date:{self.tander.data['original_published_date']}, Tender No.: {self.tander.data.get('tender_no', 'Unknown')}")
            self.tander.data['documents'] = None

        try:
            self.tander.data['closing_date'] = driver.find_element(By.XPATH, "//td[normalize-space()='Bid Submission End Date']/following-sibling::td[2]").text
            self.tander.data['closing_date'] = fn.format_date(date_str=self.tander.data['closing_date'], fmt_from=EXISTING_DATE_FORMAT)
        except:
            self.logger.log(message=f"closing_date not found in Date:{self.tander.data['original_published_date']}, Tender No.: {self.tander.data.get('tender_no', 'Unknown')}")
            self.tander.data['closing_date'] = None

        try:
            self.tander.data['uid'] = driver.find_element(By.XPATH, "//td[normalize-space()='Tender Reference Number']/following-sibling::td[2]").text
        except:
            self.logger.log(message=f"uid not found in Date:{self.tander.data['original_published_date']}, Tender No.: {self.tander.data.get('tender_no', 'Unknown')}")
            self.tander.data['uid'] = None

        self.tander.cleanup()
        self.logger.log(message=f"Data fetched Date:{self.tander.data['original_published_date']}, Tender No.: {self.tander.data['tender_no']}", category='INFO')


if __name__ == '__main__':
    try:
        Scraper()
    except Exception as e:
        logger.log(message="Error while running script.", category='ERROR', exception=e)
# =======
from bidsinfoglobal import functions as fn
from bidsinfoglobal import config
from bidsinfoglobal.logs import Logging
from bidsinfoglobal.bigclass import Tenders, ContractAwards
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.wait import WebDriverWait
from selenium.webdriver import ActionChains
from selenium.webdriver.common.keys import Keys
import time
import json
from datetime import date, datetime, timedelta
import csv
import os
import pandas as pd
import gc

# ---------------- CONFIG ---------------- #
delta_count = 0   # time delta count
threshold = date.today() - timedelta(delta_count)

TANDER_URL = "https://eprocure.gov.in/cppp/latestactivetendersnew/cpppdata"
GLOBAL_TENDERS_URL = "https://eprocure.gov.in/cppp/globaltenders/cpppdata"
HIGHVALUE_TENDERS_URL = "https://eprocure.gov.in/cppp/highvaluetenders/cpppdata"
AWARD_URL = None

SCRIPT_NAME = "CentralCppp"

tander_json_file = f"{config.TMP_DIR}/TD_{SCRIPT_NAME}-{fn.get_dwt('%Y-%m-%d-%H-%M-%S')}.json"
tander_csv_file = f"TD_{SCRIPT_NAME}-{fn.get_dwt('%Y-%m-%d-%H-%M-%S')}.csv"
global_tenders_json_file = f"{config.TMP_DIR}/TD_GLOBAL_{SCRIPT_NAME}-{fn.get_dwt('%Y-%m-%d-%H-%M-%S')}.json"
global_tander_csv_file = f"TD_GLOBAL_{SCRIPT_NAME}-{fn.get_dwt('%Y-%m-%d-%H-%M-%S')}.csv"
highvalue_tenders_json_file = f"{config.TMP_DIR}/TD_HIGHVALUE_{SCRIPT_NAME}-{fn.get_dwt('%Y-%m-%d-%H-%M-%S')}.json"
highvalue_tander_csv_file = f"TD_HIGHVALUE_{SCRIPT_NAME}-{fn.get_dwt('%Y-%m-%d-%H-%M-%S')}.csv"

logs = Logging(script_name=SCRIPT_NAME)

# ---------------- HELPERS ---------------- #
def csv_to_json_process(csv_file_path, json_file_path):
    """Convert CSV file to JSON file and delete CSV."""
    try:
        df = pd.read_csv(csv_file_path)
        json_data = df.to_json(orient="records", lines=False)
        json_data = json_data.replace(r"\/", "/")
        json_object = json.loads(json_data)
        with open(json_file_path, "w") as json_file:
            json.dump(json_object, json_file, indent=4)
        time.sleep(2)
        if os.path.isfile(csv_file_path):
            try:
                os.remove(csv_file_path)
                logs.log(message=f"CSV File '{csv_file_path}' deleted successfully.", category='INFO')
            except Exception as e:
                logs.log(message=f"Error deleting the file: {e}", category='ERROR')
    except Exception as e:
        logs.log(message=f"An error occurred while processing CSV to JSON: {e}", category="ERROR")


def clear_extra_tabs(driver):
    for tab in driver.window_handles[1:]:
        driver.switch_to.window(tab)
        driver.close()
    driver.switch_to.window(driver.window_handles[0])


# ---------------- DETAIL EXTRACTION ---------------- #
def get_tanders_data(driver, tender_title=None, state=None):
    """Fetch related tender data from detail page. Returns dict."""
    time.sleep(0.5)
    tander = Tenders(web_url_name=SCRIPT_NAME)
    tander.data['published_date'] = datetime.now().strftime('%Y/%m/%d %H:%M:%S')

    def safe_find_text(xpath, default=None):
        try:
            return driver.find_element(By.XPATH, xpath).text
        except:
            return default

    def safe_find_attr(xpath, attr, default=None):
        try:
            return driver.find_element(By.XPATH, xpath).get_attribute(attr)
        except:
            return default

    # original published date (detail page)
    try:
        opd = safe_find_text("//td[normalize-space()='ePublished Date']/following-sibling::td[2]")
        tander.data['original_published_date'] = fn.format_date(date_str=opd, fmt_from="%d-%b-%Y %I:%M %p") if opd else None
    except Exception:
        logs.log(message=f"original_published_date not found for tender.", category='ERROR')
        tander.data['original_published_date'] = None

    # tender number / uid
    try:
        tander.data['tender_no'] = safe_find_text("//td[normalize-space()='Tender Reference Number']/following-sibling::td[2]")
    except:
        logs.log(message=f"tender_no not found for tender.", category='ERROR')
        tander.data['tender_no'] = None

    # address and location
    try:
        address = safe_find_text("//td[normalize-space()='Address']/ancestor::tr/td[3]/div")
        location = safe_find_text("//td[normalize-space()='Location']/following-sibling::td[2]")
        if state:
            tander.data['address'] = (address or '').strip() + ', ' + (location or '').strip() + ', ' + state
        else:
            tander.data['address'] = (address or '').strip() + ', ' + (location or '').strip()
    except:
        logs.log(message=f"address not found for tender {tander.data.get('tender_no')}", category='INFO')
        tander.data['address'] = None

    # authority name
    try:
        tander.data['authority_name'] = safe_find_text("//td[normalize-space()='Organisation Name']/ancestor::tr/td[3]/div")
    except:
        logs.log(message=f"authority_name not found for tender {tander.data.get('tender_no')}", category='INFO')
        tander.data['authority_name'] = None

    # contact person
    try:
        tander.data['contact_person'] = safe_find_text("//td[normalize-space()='Name']/ancestor::tr/td[3]/div")
    except:
        logs.log(message=f"contact_person not found for tender {tander.data.get('tender_no')}", category='INFO')
        tander.data['contact_person'] = None

    # description
    try:
        tander.data['description'] = safe_find_text("//td[normalize-space()='Work Description']/following-sibling::td[2]/div")
    except:
        logs.log(message=f"description not found for tender {tander.data.get('tender_no')}", category='INFO')
        tander.data['description'] = None

    # title
    try:
        tander.data['tender_title'] = tender_title
    except:
        logs.log(message=f"tender_title not set for tender {tander.data.get('tender_no')}", category='INFO')
        tander.data['tender_title'] = None

    # static fields
    tander.data['tender_type'] = 'Live'
    tander.data['country'] = 'India'
    tander.data['regions'] = 'South Asia, Asia'
    tander.data['tender_competition'] = 'Not-Specified'
    tander.data['telephone'] = "Refer Documents"
    tander.data['fax_number'] = "Refer Documents"
    tander.data['email'] = "Refer Documents"

    # EMD
    try:
        emd = safe_find_text("//td[contains(normalize-space(),'EMD')]/following-sibling::td[2]")
        if emd:
            tander.data['emd'] = int(emd.replace('₹', '').replace(',', '').strip())
        else:
            tander.data['emd'] = None
    except:
        logs.log(message=f"emd not parsed for tender {tander.data.get('tender_no')}", category='INFO')
        tander.data['emd'] = None

    tander.data['estimated_cost'] = "Refer Documents"

    # documents
    try:
        tander.data['documents'] = safe_find_attr("//td[normalize-space()='Tender Document']/following-sibling::td[2]//a", "href")
    except:
        logs.log(message=f"documents not found for tender {tander.data.get('tender_no')}", category='INFO')
        tander.data['documents'] = None

    # closing date
    try:
        cd = safe_find_text("//td[normalize-space()='Bid Submission End Date']/following-sibling::td[2]")
        tander.data['closing_date'] = fn.format_date(date_str=cd, fmt_from="%d-%b-%Y %I:%M %p") if cd else None
    except:
        logs.log(message=f"closing_date not found for tender {tander.data.get('tender_no')}", category='INFO')
        tander.data['closing_date'] = None

    try:
        tander.data['uid'] = safe_find_text("//td[normalize-space()='Tender Reference Number']/following-sibling::td[2]")
    except:
        logs.log(message=f"uid not found for tender {tander.data.get('tender_no')}", category='INFO')
        tander.data['uid'] = None

    tander.cleanup()
    logs.log(message=f"Data Fetched Date:{tander.data.get('original_published_date')}, Tender No.: {tander.data.get('tender_no')}", category='INFO')
    return tander.data


# ---------------- FETCH FUNCTION ---------------- #
def fatch_data(fatch_url, csv_file_path, state_find=0, retries=3):
    """Main function to fetch tenders with pre-check on main page date and CAPTCHA handling."""
    try:
        driver = fn.init_chrome_driver(options_list=['--ignore-certificate-errors','--ignore-ssl-errors','--headless'])
        driver.maximize_window()
        fn.load_page(driver=driver, url=fatch_url, attempts=5)
    except Exception as e:
        logs.log(message=f"url load fail, error: {str(e)}", category='ERROR')
        raise ValueError("URL not fetched")

    MAX_RECORDS_PER_SESSION = 5000
    MAX_SKIP_LIMIT = 10000

    threshold_matched = False
    page_count = 1
    records_processed = 0
    skipped_count = 0

    try:
        file_exists = os.path.isfile(csv_file_path)
        with open(csv_file_path, mode='a', newline='', encoding='utf-8') as file:
            writer = None

            while not threshold_matched and skipped_count < MAX_SKIP_LIMIT:
                all_links = WebDriverWait(driver, 10).until(EC.presence_of_all_elements_located((By.XPATH,  "//table[@id='table']/tbody//tr")))

                for link in all_links:
                    if skipped_count >= MAX_SKIP_LIMIT:
                        logs.log(message=f"Reached skip limit ({MAX_SKIP_LIMIT}). Stopping script.", category='INFO')
                        threshold_matched = True
                        break

                    # read date from main page cell ./td[2]
                    try:
                        date_text = link.find_element(By.XPATH, "./td[2]").text.strip()
                        try:
                            tender_date = datetime.strptime(date_text, "%d-%b-%Y %I:%M %p").date()
                        except:
                            tender_date = None
                    except Exception:
                        tender_date = None

                    if tender_date != threshold:
                        skipped_count += 1
                        logs.log(message=f"Skipping tender (Main page date: {tender_date}) — not matching threshold ({threshold}) | Total skipped: {skipped_count}", category='INFO')
                        continue

                    # date matched -> extract some list-level fields then open detail page
                    try:
                        page_url_elem = link.find_element(By.XPATH, "./td[5]/a")
                        title = link.find_element(By.XPATH, "./td[5]").text
                        try:
                            state = link.find_element(By.XPATH, "./td[6]").text if state_find == 1 else None
                        except:
                            state = None
                    except Exception as e:
                        logs.log(message=f"Error reading link/title: {e}", category='ERROR')
                        continue

                    # open detail page in new tab
                    try:
                        ActionChains(driver).key_down(Keys.CONTROL).click(page_url_elem).key_up(Keys.CONTROL).perform()
                        driver.switch_to.window(driver.window_handles[1])
                    except Exception as e:
                        logs.log(message=f"Error opening detail tab: {e}", category='ERROR')
                        clear_extra_tabs(driver)
                        driver.switch_to.window(driver.window_handles[0])
                        continue

                    # CAPTCHA solver only for central pages (state_find==0)
                    if state_find == 0:
                        try:
                            captcha_img = WebDriverWait(driver, 3).until(EC.presence_of_element_located((By.XPATH, "//img[@title='Image CAPTCHA']")))
                            captcha_text = captcha_img.get_attribute('alt')
                            if captcha_text:
                                driver.find_element(By.XPATH, "//input[@id='edit-captcha-response']").send_keys(captcha_text)
                                driver.find_element(By.XPATH, "//input[@id='edit-save']").click()
                                # logs.log(message="CAPTCHA auto-solved.", category='INFO')
                                time.sleep(1)
                        except Exception:
                            # if captcha not present or solver fails, continue normally
                            pass

                    # fetch details
                    try:
                        tender_data = get_tanders_data(driver, tender_title=title, state=state)
                    except Exception as e:
                        logs.log(message=f"Error fetching tender data: {e}", category='ERROR')
                        driver.close()
                        driver.switch_to.window(driver.window_handles[0])
                        clear_extra_tabs(driver)
                        continue

                    # stop if tender's original published date older than threshold (older check)
                    try:
                        if tender_data.get('original_published_date') is not None and datetime.strptime(tender_data['original_published_date'], '%Y/%m/%d %H:%M:%S').date() < threshold:
                            logs.log(message="Time delta match — older date found, stopping fetch.", category='INFO')
                            driver.close()
                            driver.switch_to.window(driver.window_handles[0])
                            threshold_matched = True
                            break
                    except Exception:
                        # parsing error, don't stop; continue to write if needed
                        pass

                    # write to CSV
                    try:
                        if writer is None:
                            headers = list(tender_data.keys())
                            writer = csv.DictWriter(file, fieldnames=headers)
                            if not file_exists:
                                writer.writeheader()
                                file_exists = True

                        writer.writerow(tender_data)
                        file.flush()
                        records_processed += 1
                    except Exception as e:
                        logs.log(message=f"Error writing CSV: {e}", category='ERROR')

                    # cleanup and return to main tab
                    try:
                        driver.close()
                        driver.switch_to.window(driver.window_handles[0])
                    except Exception:
                        clear_extra_tabs(driver)
                        driver.switch_to.window(driver.window_handles[0])

                    del tender_data
                    gc.collect()

                    # restart chrome periodically to free memory
                    if records_processed > 0 and records_processed % MAX_RECORDS_PER_SESSION == 0:
                        logs.log(message="Restarting Chrome to free memory...", category='INFO')
                        try:
                            driver.quit()
                        except:
                            pass
                        time.sleep(2)
                        driver = fn.init_chrome_driver(options_list=['--ignore-certificate-errors','--ignore-ssl-errors','--headless'])
                        fn.load_page(driver=driver, url=fatch_url, attempts=5)
                        break  # reload links on new session

                # next page
                if not threshold_matched and skipped_count < MAX_SKIP_LIMIT:
                    try:
                        next_page = driver.find_element(By.XPATH, "//div[@align='right']//a[@class='paginate_button'][normalize-space()='Next »']")
                        if not next_page:
                            threshold_matched = True
                            try:
                                driver.close()
                            except:
                                pass
                        else:
                            next_page.click()
                            logs.log(message=f"Page:{page_count} data Fetched complete (Processed: {records_processed}, Skipped: {skipped_count})", category='INFO')
                            page_count += 1
                            time.sleep(3)
                    except Exception:
                        threshold_matched = True

    except Exception as e:
        if retries == 0:
            logs.log(message=f"Ran out of retries. Tender details page isn't loading. TERMINATING SCRIPT. Error: {e}", category='CRITICAL', exception=e)
            try:
                clear_extra_tabs(driver)
            except:
                pass
            return False
        else:
            logs.log(message=f"Error occurred while parsing tender details page: {e}. Retries left: {retries}", category='ERROR', exception=e)
            retries -= 1
            time.sleep(2)
            try:
                clear_extra_tabs(driver)
            except:
                pass
            return fatch_data(fatch_url, csv_file_path, state_find=state_find, retries=retries)

    finally:
        try:
            driver.quit()
        except:
            pass
        gc.collect()

    logs.log(message=f"Completed fetching {records_processed} tenders, skipped {skipped_count} (Threshold: {threshold})", category='INFO')
    return True


# ---------------- EXECUTION ---------------- #
if __name__ == "__main__":
    # CENTRAL TENDERS
    fatch_data(fatch_url=TANDER_URL, csv_file_path=tander_csv_file)
    time.sleep(5)
    csv_to_json_process(csv_file_path=tander_csv_file, json_file_path=tander_json_file)
    logs.log(message=f"Completed fetching and JSON conversion for TANDER data", category='INFO')
    time.sleep(2)

    # GLOBAL TENDERS
    GLOBAL_TENDERS_STATE_URL = r"https://eprocure.gov.in/cppp/globaltenders/mmpdata"
    fatch_data(fatch_url=GLOBAL_TENDERS_URL, csv_file_path=global_tander_csv_file)
    logs.log(message=f"Completed fetching GLOBAL_TENDER data", category='INFO')
    time.sleep(2)
    fatch_data(fatch_url=GLOBAL_TENDERS_STATE_URL, csv_file_path=global_tander_csv_file, state_find=1)
    csv_to_json_process(csv_file_path=global_tander_csv_file, json_file_path=global_tenders_json_file)
    logs.log(message=f"Completed fetching and JSON conversion for GLOBAL_TENDER data", category='INFO')
    time.sleep(2)

    # HIGHVALUE TENDERS
    HIGHVALUE_TENDERS_STATE_URL = r"https://eprocure.gov.in/cppp/highvaluetenders/mmpdata"
    fatch_data(fatch_url=HIGHVALUE_TENDERS_URL, csv_file_path=highvalue_tander_csv_file)
    logs.log(message=f"Completed fetching HIGHVALUE_TENDER data", category='INFO')
    time.sleep(2)
    fatch_data(fatch_url=HIGHVALUE_TENDERS_STATE_URL, csv_file_path=highvalue_tander_csv_file, state_find=1)
    csv_to_json_process(csv_file_path=highvalue_tander_csv_file, json_file_path=highvalue_tenders_json_file)
    logs.log(message=f"Completed fetching and JSON conversion for HIGHVALUE_TENDER data", category='INFO')
    time.sleep(2)

    while logs.log_queue:
        time.sleep(0.1)
# >>>>>>> Stashed changes
