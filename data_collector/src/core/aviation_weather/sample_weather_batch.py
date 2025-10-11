from ..base_scraper import BaseScraper
import requests
import json
import logging
import time
from datetime import datetime, timezone
from ...config import Config
from pathlib import Path
from typing import Dict, Any, List

class Weather_data(BaseScraper):
    def __init__(self):#calls the constructor of the parent class, BaseScraper
        super().__init__("https://aviationweather.gov/api/data/station")
        # --- AWC API User-Agent (Required) ---
        # defines the required HTTP headers for the Aviation Weather Center (AWC) API requests
        self.AWC_HEADERS = {
            'User-Agent': 'AU/1.0 (augustauniversity.edu, bkoseoglu@augusta.edu)', 
            'Accept': 'application/json' 
        }
        # dictionary that stores the locations and their corresponding ICAO code
        self.locations={"Augusta, GA (US)": "KAGS"}    
        #"Miami, FL (US)": "KMIA",      
        #"Honolulu, HI (US)": "PHNL",  
        #"Singapore (SG)": "WSSS",      
        #"Rotterdam (NL)": "EHRD",      
        #"Tokyo (JP)": "RJAA",          
        #"Cape Town (ZA)": "FACT",      
        
    # we're creating a dictinary inside the webscrape file
    def parse_content(self, compiled_documents):
        pass    
    #test function that scrapes and compiles weather data for a fixed location (Augusta, GA) into a JSON document.
    def scrape_website(self):
        start_time = time.time()
        
        self.logger.info(f"--- Starting new batch cycle at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} ---")
        icao_id=self.locations.get("Augusta, GA (US)")
        location_name="Augusta, GA (US)"            
         
        self.logger.info(f"Manual Test: Processing ICAO {icao_id} ({location_name})")
        
        metar_data = self.get_aviation_data(icao_id, data_type="metar")
        taf_data = self.get_aviation_data(icao_id, data_type="taf")
        if metar_data or taf_data:
            metar_obs = metar_data[0] if metar_data else {}
            request_id = datetime.now().strftime('%Y%m%d%H%M%S')
            
            rag_document = {
                "doc_id": f"AWC_{icao_id}_BATCH",
                "original_request_id": "BATCH_RUN",
                "location_name": location_name,
                "location_icao": icao_id,
                "original_coordinates": "N/A (ICAO lookup not needed in this test)",
                "data_source": "Aviation Weather Center (AWC)",
                "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
                
                "current_conditions_summary": metar_obs.get('wx_string') or metar_obs.get('raw_text', 'No current observation available.'),
                "visibility_and_winds": f"Visibility: {metar_obs.get('visibility_statute_mi', 'N/A')} mi. Wind: {metar_obs.get('wind_dir_degrees', 'N/A')} deg at {metar_obs.get('wind_speed_kt', 'N/A')} kt.",
                
                "metar_data": metar_data,
                "taf_data": taf_data,
            }
        else:
            self.logger.warning(f"Manual Test: Skipping {location_name}: No data found.")

        #using the base class to use the reterieved data in the system
        site_data = json.dumps(rag_document, sort_keys=True, separators=(",", ":"), ensure_ascii=False) 
        #calculate a unique hash of the JSON data. Hashing is used to determine if the weather data has changed since the last scrape.       
        self.new_hashes[self.url] = (self.hash_scraped_data(site_data), datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S"))
        self.save_hash_data() #for development, this will be sent to RabbitMQ eventually, saves the new hash.

        if self.is_new_hash(self.url): #compares the value of new and old hash data
            self.save_scraped_data(rag_document,self.locations.get("Augusta, GA (US)")) #saving hashed data
        return rag_document 
    
    # --- Helper Functions (Station Lookup and Data Retrieval) ---
    #this function is responsible for making the actual API calls to the AWC and handling potential errors.
    def get_aviation_data(self, icao_id: str, data_type: str = "metar") -> List[Dict[str, Any]] | None:
        """
        Retrieves METAR (current observation) or TAF (terminal forecast) data for a single ICAO ID.        """
        
        url = f"https://aviationweather.gov/api/data/{data_type}"
        params = {
            'ids': icao_id,
            'format': 'json',
            'hours': 1, 
            'decoded': 'true' 
        }
        
        try:           
            response = requests.get(url, headers=self.AWC_HEADERS, params=params, timeout=Config.TIMEOUT)
            response.raise_for_status() 
            data = response.json() #parsing the JSON response from the API
            if data:
                self.logger.debug(f"Successfully retrieved {data_type} data for {icao_id}")
                return data
            else:
                self.logger.warning(f"No {data_type} data returned for {icao_id}. Empty array in response.")
                return None
        except requests.exceptions.RequestException as e:
            self.logger.warning(f"Failed to get {data_type} data for {icao_id}: {e}")
            time.sleep(1) 
        return None



    