from ..base_scraper import BaseScraper
import requests
import json
import logging
import time
from datetime import datetime, timezone
from config import Config
from pathlib import Path
from typing import Dict, Any, List

# --- Configuration & Constants ---
# This dictionary holds sample ICAO IDs for reference
GLOBAL_ICAO_BATCH = {
    "Augusta, GA (US)": "KAGS",    
    "Miami, FL (US)": "KMIA",      
    "Honolulu, HI (US)": "PHNL",  
    "Singapore (SG)": "WSSS",      
    "Rotterdam (NL)": "EHRD",      
    "Tokyo (JP)": "RJAA",          
    "Cape Town (ZA)": "FACT",      
}

class Weather_data(BaseScraper):
    def __init__(self):
        super().__init__("https://aviationweather.gov/api/data/station")
        # --- AWC API User-Agent (Required) ---
        self.AWC_HEADERS = {
            'User-Agent': 'AU/1.0 (augustauniversity.edu, bkoseoglu@augusta.edu)', 
            'Accept': 'application/json' 
        }
        self.locations={
        "Augusta, GA (US)": "KAGS",    
        "Miami, FL (US)": "KMIA",      
        "Honolulu, HI (US)": "PHNL",  
        "Singapore (SG)": "WSSS",      
        "Rotterdam (NL)": "EHRD",      
        "Tokyo (JP)": "RJAA",          
        "Cape Town (ZA)": "FACT",      
        }

    def parse_content(self, compiled_documents):
        json_payload = json.dumps(self.compiled_documents, indent=2)
    
    def hash_scraped_data(self, data):
        return super().hash_scraped_data(data)

    def scrape_website(self):
        compiled_documents: List[Dict[str, Any]] = []
        start_time = time.time()
        
        self.logger.info(f"--- Starting new batch cycle at {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} ---")
        
        for location_name, icao_id in self.locations.items():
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
                compiled_documents.append(rag_document)
            else:
                self.logger.warning(f"Manual Test: Skipping {location_name}: No data found.")

    def process_single_request(self, latitude: float, longitude: float, location_name: str, request_id: str) -> Dict[str, Any] | None:
        """
        Handles the entire flow for a single coordinate request received via RabbitMQ.
        """
        self.logger.info(f"Processing request {request_id}: {location_name} ({latitude}, {longitude})")
        icao_id = self.find_nearest_icao_station(latitude, longitude)
        if not icao_id:
            self.logger.error(f"Cannot process request {request_id}: No nearby ICAO station found.")
            return None
        metar_data = self.get_aviation_data(icao_id, data_type="metar")
        taf_data = self.get_aviation_data(icao_id, data_type="taf")

        if metar_data or taf_data:
            metar_obs = metar_data[0] if metar_data else {}
            rag_document = {
                "doc_id": f"AWC_{icao_id}_{request_id}",
                "original_request_id": request_id,
                "location_name": location_name,
                "location_icao": icao_id,
                "original_coordinates": f"{latitude},{longitude}",
                "data_source": "Aviation Weather Center (AWC)",
                "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
                "current_conditions_summary": metar_obs.get('wx_string') or metar_obs.get('raw_text', 'No current observation available.'),
                "visibility_and_winds": f"Visibility: {metar_obs.get('visibility_statute_mi', 'N/A')} mi. Wind: {metar_obs.get('wind_dir_degrees', 'N/A')} deg at {metar_obs.get('wind_speed_kt', 'N/A')} kt.",
                "metar_data": metar_data,
                "taf_data": taf_data,
            }
            self.logger.info(f"Request {request_id} complete. Document created for {icao_id}.")
            return rag_document
        else:
            self.logger.warning(f"Could not retrieve fresh weather data for {icao_id} (Request ID: {request_id}).")
            return None

    # --- Helper Functions (Station Lookup and Data Retrieval) ---

    def find_nearest_icao_station(self, latitude: float, longitude: float) -> str | None:
        """
        Finds the nearest ICAO station ID to the given latitude and longitude.
        """
        self.logger.info(f"Searching for nearest ICAO station to {latitude:.4f},{longitude:.4f}")
        lat_min = latitude - 0.5
        lat_max = latitude + 0.5
        lon_min = longitude - 0.5
        lon_max = longitude + 0.5
        params = {
            'format': 'json',
            'bbox': f"{lon_min:.4f},{lat_min:.4f},{lon_max:.4f},{lat_max:.4f}",
            'type': 'METAR'
        }
        
        try:
            response = requests.get(self.url, headers=self.AWC_HEADERS, params=params, timeout=Config.TIMEOUT)
            response.raise_for_status()
            stations = response.json()
            if stations and len(stations) > 0:
                icao_id = stations[0].get('stationId')
                self.logger.info(f"Found nearest ICAO station: {icao_id} ({stations[0].get('name')})")
                return icao_id
            else:
                self.logger.warning(f"No stations found in the bounding box.")
                time.sleep(1) 
        except requests.exceptions.RequestException as e:
            time.sleep(1)
        return None
    def get_aviation_data(self, icao_id: str, data_type: str = "metar") -> List[Dict[str, Any]] | None:
        """
        Retrieves METAR (current observation) or TAF (terminal forecast) data for a single ICAO ID.        """
        
        params = {
            'ids': icao_id,
            'format': 'json',
            'hours': 1, 
            'decoded': 'true' 
        }
        
        try:           
            response = requests.get(self.url, headers=self.AWC_HEADERS, params=params, timeout=Config.TIMEOUT)
            response.raise_for_status() 
            data = response.json()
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



    