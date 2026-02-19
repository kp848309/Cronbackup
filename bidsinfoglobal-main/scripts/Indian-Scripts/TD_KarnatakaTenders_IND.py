# AAA_new_td_karnataka_all_api_with_date_range.py
import time
import warnings
import logging
import requests
from datetime import date, datetime, timedelta
from bidsinfoglobal import bigclass, functions as fn, output_json, logs, config

# ============================================================
# CONFIG — 3 CATEGORY APIS
# ============================================================
CATEGORIES = {
    "GOODS": {
        "LIST": "https://kppp.karnataka.gov.in/supplier-registration-service/v1/api/portal-service/search-eproc-tenders?page=0&size=6000&order-by-tender-publish=true",
        "DETAIL": "https://kppp.karnataka.gov.in/supplier-registration-service/v1/api/portal-service/{nitId}/goods-tender-full-view"
    },
    "WORKS": {
        "LIST": "https://kppp.karnataka.gov.in/supplier-registration-service/v1/api/portal-service/works/search-eproc-tenders?page=0&size=6000&order-by-tender-publish=true",
        "DETAIL": "https://kppp.karnataka.gov.in/supplier-registration-service/v1/api/portal-service/{nitId}/works-tender-full-view"
    },
    "SERVICES": {
        "LIST": "https://kppp.karnataka.gov.in/supplier-registration-service/v1/api/portal-service/services/search-eproc-tenders?page=0&size=6000&order-by-tender-publish=true",
        "DETAIL": "https://kppp.karnataka.gov.in/supplier-registration-service/v1/api/portal-service/{nitId}/service-tender-full-view"
    }
}

WEB_URL_NAME = "Karnataka_CPPP_ALL"
SCRIPT_NAME = "TD_Karnataka_CPPP_ALL"
EXISTING_DATE_FORMAT = "%Y/%m/%d"

# ========== Date range configuration ==========
# START_DAYS_AGO = how many days ago is the oldest date you want (e.g. 2 means "2 days ago")
# END_DAYS_AGO   = how many days ago is the newest date you want (e.g. 0 means "today")
#
# Example: START_DAYS_AGO=2, END_DAYS_AGO=0 -> include 2 days ago, 1 day ago, and today.
#
START_DAYS_AGO = 1   # default: 1 day ago (yesterday)
END_DAYS_AGO = 0     # default: 1 day ago (yesterday)
# If you want to include "no skipping", set START_DAYS_AGO large (e.g. 30) and END_DAYS_AGO=0

logger = logs.Logging(SCRIPT_NAME)

# ============================================================
# COMMON HEADERS
# ============================================================
HEADERS = {
    'Accept': 'application/json, text/plain, */*',
    'Content-Type': 'application/json',
    'User-Agent': 'Mozilla/5.0',
    'Origin': 'https://kppp.karnataka.gov.in',
    'Referer': 'https://kppp.karnataka.gov.in/'
}


# ============================================================
# MASTER SCRAPER CLASS — Handles all 3 categories
# ============================================================
class KarnatakaScraper:

    def __init__(self, start_days_ago=START_DAYS_AGO, end_days_ago=END_DAYS_AGO, skip_limit=1000):
        # compute inclusive date range as date objects
        today = date.today()
        self.start_date = today - timedelta(days=start_days_ago)  # older bound (e.g. 2 days ago)
        self.end_date = today - timedelta(days=end_days_ago)      # newer bound (e.g. 0 == today)
        if self.start_date > self.end_date:
            # swap to make a valid range
            self.start_date, self.end_date = self.end_date, self.start_date

        self.skip_limit = skip_limit
        self.final_data = []

        logger.log(f"Starting ALL-TENDER SCRAPING for date range = {self.start_date.isoformat()} to {self.end_date.isoformat()}", category="INFO")

        self.run_all_categories()
        self.save_final_json()

    # ======================================================
    def run_all_categories(self):
        for category_name, api in CATEGORIES.items():
            logger.log(f"============== {category_name} START ==============", category="INFO")

            list_url = api["LIST"]
            detail_url = api["DETAIL"]

            self.scrape_category(category_name, list_url, detail_url)

            logger.log(f"============== {category_name} DONE ==============", category="INFO")

    # ======================================================
    def scrape_category(self, category, list_url, detail_url):
        logger.log(f"Fetching {category} list…", category="INFO")

        payload = {
            "tenderNumber": "",
            "category": category,
            "status": "PUBLISHED",
            "publishedFromDate": None,
            "publishedToDate": None,
            "title": "",
            "location": None,
            "tenderClosureFromDate": None,
            "tenderClosureToDate": None
        }

        response = requests.post(list_url, json=payload, headers=HEADERS, timeout=60)
        data_list = response.json()

        if not isinstance(data_list, list):
            logger.log(f"{category} LIST API ERROR: Invalid format", category="CRITICAL")
            return

        logger.log(f"{category} returned {len(data_list)} tenders", category="INFO")

        skipped = 0
        scraped = 0

        for row in data_list:
            if skipped >= self.skip_limit:
                logger.log(f"{category}: Skip limit reached {self.skip_limit} → stopping category", category="INFO")
                break

            published = row.get("publishedDate")
            if not published:
                skipped += 1
                continue

            # published format: "14-11-2025 09:03:39"
            try:
                date_only_str = published.split(" ")[0]  # "14-11-2025"
                published_dt = datetime.strptime(date_only_str, "%d-%m-%Y").date()
            except Exception:
                skipped += 1
                continue

            # If published_dt not in inclusive [start_date, end_date] -> skip
            if not (self.start_date <= published_dt <= self.end_date):
                skipped += 1
                if skipped % 50 == 0:
                    logger.log(f"{category}: Skipped {skipped}", category="INFO")
                continue

            # convert original_published_date to desired format YYYY/MM/DD
            original_published_date = fn.format_date(published_dt.strftime("%Y/%m/%d"), "%Y/%m/%d")

            nit_id = row.get("nitId")
            if not nit_id:
                continue

            # detail API call
            detail_url_final = detail_url.format(nitId=nit_id)
            details = self.get_detail(detail_url_final)
            if not details:
                continue

            dto = details.get("noticeInvitingTenderDTO", {})
            sch = details.get("tenderSchedule", {})
            td = bigclass.Tenders(WEB_URL_NAME)

            # =========== FIELD MAPPING (same as earlier) ===========
            td.data["authority_name"] = sch.get("deptName")
            td.data["address"] = sch.get("locationName")
            td.data["state"] = "Karnataka"

            tel = dto.get("officeNumber") or dto.get("mobileNumber")
            td.data["telephone"] = tel if tel else "Refer Documents"

            td.data["fax_number"] = "Refer Documents"
            td.data["email"] = "Refer Documents"

            td.data["contact_person"] = dto.get("contactPerson")
            td.data["tender_title"] = sch.get("title")
            td.data["description"] = sch.get("description")

            td.data["tender_type"] = "Live"
            td.data["tender_no"] = sch.get("tenderNumber")
            td.data["tender_competition"] = "Domestic Competitive Bidding"

            td.data["original_published_date"] = original_published_date
            td.data["closing_date"] = datetime.strptime(dto.get("tenderReceiptClose").split(' ')[0], "%d-%m-%Y").date()
            td.data["closing_date"] =  fn.format_date(td.data["closing_date"].strftime("%Y/%m/%d"), "%Y/%m/%d")
            td.data["country"] = "India"
            # EMD with ₹
            emd_val = dto.get("emd")
            if emd_val:
                emd_val = f"₹{str(emd_val).strip()}"
            td.data["emd"] = emd_val if emd_val else "Refer Documents"

            # Estimated Cost
            ecv_val = sch.get("ecv")
            if ecv_val:
                ecv_val = f"₹{str(ecv_val).strip()}"
            td.data["estimated_cost"] = ecv_val if ecv_val else "Refer Documents"

            td.data["documents"] = "https://kppp.karnataka.gov.in/"
            td.data["regions"] = "South Asia, SAARC, Asia"
            td.data["funding_agency"] = "Self-Funded"
            td.data["uid"] = sch.get("tenderNumber")

            td.data["published_date"] = fn.get_dwt()

            # cleanup + append to final_data
            td.cleanup(filler="", translate_fields=[])
            self.final_data.append(td.data)
            scraped += 1

            logger.log(f"{category}: Scraped {scraped}", category="INFO")
            time.sleep(0.15)

        logger.log(f"{category}: Finished. Scraped={scraped}, Skipped={skipped}", category="INFO")

    # ======================================================
    def get_detail(self, url):
        for _ in range(3):
            try:
                resp = requests.get(url, headers=HEADERS, timeout=60)
                if resp.status_code == 200:
                    return resp.json()
            except:
                time.sleep(1)
        return None

    # ======================================================
    def save_final_json(self):
        save = output_json.DataSaver(SCRIPT_NAME, fields=config.TD_FIELDS)
        for item in self.final_data:
            save.update(item)
        save.save_to_json()
        logger.log(f"FINAL JSON SAVED WITH TOTAL = {len(self.final_data)} tenders", category="INFO")


# ============================================================
# ENTRY POINT
# ============================================================
if __name__ == "__main__":
    # Example: to include a wider range, change START_DAYS_AGO & END_DAYS_AGO above
    KarnatakaScraper(start_days_ago=START_DAYS_AGO, end_days_ago=END_DAYS_AGO, skip_limit=1000)




# ============================================================
# CONFIG — 3 CATEGORY APIS FOR AWARDED
# ============================================================
CATEGORIES = {
    "GOODS": {
        "LIST": "https://kppp.karnataka.gov.in/supplier-registration-service/v1/api/portal-service/search-eproc-tenders?page=0&size=6000&order-by-tender-publish=true",
        "DETAIL": "https://kppp.karnataka.gov.in/supplier-registration-service/v1/api/portal-service/{nitId}/goods-tender-full-view"
    },
    "WORKS": {
        "LIST": "https://kppp.karnataka.gov.in/supplier-registration-service/v1/api/portal-service/works/search-eproc-tenders?page=0&size=6000&order-by-tender-publish=true",
        "DETAIL": "https://kppp.karnataka.gov.in/supplier-registration-service/v1/api/portal-service/{nitId}/works-tender-full-view"
    },
    "SERVICES": {
        "LIST": "https://kppp.karnataka.gov.in/supplier-registration-service/v1/api/portal-service/services/search-eproc-tenders?page=0&size=6000&order-by-tender-publish=true",
        "DETAIL": "https://kppp.karnataka.gov.in/supplier-registration-service/v1/api/portal-service/{nitId}/service-tender-full-view"
    }
}

WEB_URL_NAME = "Karnataka_CA"
SCRIPT_NAME = "CA_Karnataka"
EXISTING_DATE_FORMAT = "%Y/%m/%d"


logger = logs.Logging(SCRIPT_NAME)


HEADERS = {
    'Accept': 'application/json, text/plain, */*',
    'Content-Type': 'application/json',
    'User-Agent': 'Mozilla/5.0',
    'Origin': 'https://kppp.karnataka.gov.in',
    'Referer': 'https://kppp.karnataka.gov.in/'
}


# ============================================================
# MASTER SCRAPER CLASS
# ============================================================
class KarnatakaAwardScraper:

    def __init__(self, start_days_ago=START_DAYS_AGO, end_days_ago=END_DAYS_AGO, skip_limit=1000):

        today = date.today()
        self.start_date = today - timedelta(days=start_days_ago)
        self.end_date = today - timedelta(days=end_days_ago)
        if self.start_date > self.end_date:
            self.start_date, self.end_date = self.end_date, self.start_date

        self.skip_limit = skip_limit
        self.final_data = []

        logger.log(f"Starting AWARDED scraping for {self.start_date} → {self.end_date}", category="INFO")

        self.run_all_categories()
        self.save_final_json()

    # ======================================================
    def run_all_categories(self):
        for category_name, api in CATEGORIES.items():
            logger.log(f"============== {category_name} AWARDED START ==============", category="INFO")
            self.scrape_category(category_name, api["LIST"], api["DETAIL"])
            logger.log(f"============== {category_name} AWARDED DONE ==============", category="INFO")

    # ======================================================
    def scrape_category(self, category, list_url, detail_url):

        logger.log(f"Fetching {category} AWARDED list…", category="INFO")

        payload = {
            "tenderNumber": "",
            "category": category,
            "status": "AWARDED",
            "publishedFromDate": None,
            "publishedToDate": None,
            "title": "",
            "location": None,
            "tenderClosureFromDate": None,
            "tenderClosureToDate": None
        }

        response = requests.post(list_url, json=payload, headers=HEADERS, timeout=60)
        data_list = response.json()

        if not isinstance(data_list, list):
            logger.log(f"{category} AWARDED list invalid", category="CRITICAL")
            return

        logger.log(f"{category}: {len(data_list)} AWARDED records", category="INFO")

        skipped = 0
        scraped = 0

        for row in data_list:

            if skipped >= self.skip_limit:
                logger.log("Skip limit 1000 reached", category="INFO")
                break

            published = row.get("publishedDate")
            if not published:
                skipped += 1
                continue

            try:
                date_str = published.split(" ")[0]
                dt_pub = datetime.strptime(date_str, "%d-%m-%Y").date()
            except:
                skipped += 1
                continue

            if not (self.start_date <= dt_pub <= self.end_date):
                skipped += 1
                continue

            original_awards_publish_date = fn.format_date(dt_pub.strftime("%Y/%m/%d"), "%Y/%m/%d")

            nit_id = row.get("nitId")
            if not nit_id:
                continue

            # -----------------------------------------------------
            # DETAIL API
            details = self.get_detail(detail_url.format(nitId=nit_id))
            if not details:
                continue

            dto = details.get("noticeInvitingTenderDTO", {})
            sch = details.get("tenderSchedule", {})
            bid = details.get("tenderAwardDatesDTO").get("listOfBidderDonePBGDTO", [{}])

            # -----------------------------------------------------
            # CONTRACT AWARD MAPPING
            td = bigclass.ContractAwards(WEB_URL_NAME)

            td.data["org_name"] = sch.get("deptName")
            td.data["org_address"] = sch.get("locationName")

            tel = dto.get("officeNumber") or dto.get("mobileNumber")
            td.data["telephone_no"] = tel if tel else "Refer Documents"

            td.data["fax_number"] = "Refer Documents"
            td.data["title"] = sch.get("title")
            td.data["email"] = "Refer Documents"
            td.data["contact_person"] = dto.get("contactPerson")
            td.data["state"] = "Karnataka"

            td.data["big_ref_no"] = sch.get("tenderNumber")
            td.data["documents"] = "https://kppp.karnataka.gov.in/"

            td.data["bidding_type"] = dto.get("invitingStrategyText")
            td.data["project_location"] = sch.get("locationName")
            td.data["contractor_details"] = bid[0].get("name")
            

            td.data["tender_notice_no"] = sch.get("tenderNumber")
            td.data["description"] = sch.get("description")

            td.data["sectors"] = []
            td.data["regions"] = "South Asia, SAARC, Asia"
            td.data["cpv_codes"] = []

            td.data["funding_agency"] = "Self-Funded"
            td.data["original_awards_publish_date"] = original_awards_publish_date
            td.data["awards_published_date"] = fn.get_dwt()

            td.data["script_name"] = WEB_URL_NAME
            td.data["uid"] = sch.get("tenderNumber")

            td.cleanup(filler="", translate_fields=[])
            self.final_data.append(td.data)

            scraped += 1
            logger.log(f"{category}: Award scraped {scraped}", category="INFO")

            time.sleep(0.15)

    # ======================================================
    def get_detail(self, url):
        for _ in range(3):
            try:
                resp = requests.get(url, headers=HEADERS, timeout=60)
                if resp.status_code == 200:
                    return resp.json()
            except:
                time.sleep(1)
        return None

    # ======================================================
    def save_final_json(self):
        save = output_json.DataSaver(SCRIPT_NAME, fields=config.CA_FIELDS)

        for item in self.final_data:
            save.update(item)

        save.save_to_json()

        logger.log(f"FINAL AWARD JSON SAVED ({len(self.final_data)} records)", category="INFO")



# ============================================================
# ENTRY POINT
# ============================================================
if __name__ == "__main__":
    KarnatakaAwardScraper(start_days_ago=START_DAYS_AGO, end_days_ago=END_DAYS_AGO)
