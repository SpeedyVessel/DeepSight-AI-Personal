import openmeteo_requests, pandas as pd, requests_cache, json, struct
from datetime import datetime, timezone
from retry_requests import retry
from ..base_scraper import BaseScraper

class Meteo_api_wave(BaseScraper):
    def __init__(self, publisher):
        super().__init__("https://marine-api.open-meteo.com/v1/marine", publisher)
        self.cache_session = requests_cache.CachedSession('.cache', expire_after = 3600)
        self.retry_session = retry(self.cache_session, retries = 5, backoff_factor = 0.2)
        self.openmeteo = openmeteo_requests.Client(session = self.retry_session)
        self.params = {
        	"latitude": 52.52,
        	"longitude": 13.41,
        	"current": ["wave_height", "wave_direction", "wave_period", "wind_wave_peak_period", "wind_wave_height", "wind_wave_direction", "wind_wave_period", "swell_wave_height", "swell_wave_direction", "swell_wave_period", "swell_wave_peak_period", "secondary_swell_wave_height", "secondary_swell_wave_period", "secondary_swell_wave_direction", "tertiary_swell_wave_height", "tertiary_swell_wave_period", "tertiary_swell_wave_direction", "sea_surface_temperature", "ocean_current_velocity", "ocean_current_direction", "sea_level_height_msl"],
        	"forecast_days": 1,
        	"wind_speed_unit": "kn",
        	"temporal_resolution": "hourly_6",
        	"cell_selection": "sea",
        }

    def scrape_website(self)-> dict:
        location = self.get_location()
        self.params["latitude"]=location[0]
        self.params["longitude"]=location[1]

        responses = self.openmeteo.weather_api(self.url, params=self.params)

        response = responses[0]
        print(f"Coordinates: {response.Latitude()}°N {response.Longitude()}°E")
        print(f"Elevation: {response.Elevation()} m asl")
        print(f"Timezone difference to GMT+0: {response.UtcOffsetSeconds()}s")
        print(f"API URL: {self.url}")  # or however you're accessing it
        current = response.Current()
        print(f"Number of variables: {current.VariablesLength()}")
        for i in range(current.VariablesLength()):
            try:
                val = current.Variables(i).Value()
                print(f"Variable {i}: {val}")
            except Exception as e:
                print(f"Variable {i}: Error - {e}")

        # Process current data. The order of variables needs to be the same as requested.
        
        current_wave_height = self.safe_get_value(current, 0)
        current_wave_direction = self.safe_get_value(current, 1)
        current_wave_period = self.safe_get_value(current, 2)
        current_wind_wave_peak_period = self.safe_get_value(current, 3)
        current_wind_wave_height = self.safe_get_value(current, 4)
        current_wind_wave_direction = self.safe_get_value(current, 5)
        current_wind_wave_period = self.safe_get_value(current, 6) 
        current_swell_wave_height = self.safe_get_value(current, 7)
        current_swell_wave_direction = self.safe_get_value(current, 8)
        current_swell_wave_period = self.safe_get_value(current, 9)
        current_swell_wave_peak_period = self.safe_get_value(current, 10)
        current_secondary_swell_wave_height = self.safe_get_value(current, 11)
        current_secondary_swell_wave_period = self.safe_get_value(current, 12)
        current_secondary_swell_wave_direction = self.safe_get_value(current, 13)
        current_tertiary_swell_wave_height = self.safe_get_value(current, 14)
        current_tertiary_swell_wave_period = self.safe_get_value(current, 15)
        current_tertiary_swell_wave_direction = self.safe_get_value(current, 16)
        current_sea_surface_temperature = self.safe_get_value(current, 17)
        current_ocean_current_velocity = self.safe_get_value(current, 18)
        current_ocean_current_direction = self.safe_get_value(current, 19)
        current_sea_level_height_msl = self.safe_get_value(current, 20)

        wave_data= {
            "url": self.url,
            "scraped_timestamp": datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S'),
            "latitude": self.params["latitude"],
			"longitude": self.params["longitude"],
            "wave_height": current_wave_height,
            "wave_direction": current_wave_direction,
            "wave_period": current_wave_period,
            "wind_wave_peak_period": current_wind_wave_peak_period,
            "wind_wave_height": current_wind_wave_height,
            "wind_wave_direction": current_wind_wave_direction,
            "wind_wave_period": current_wind_wave_period,
            "swell_wave_height": current_swell_wave_height,
            "swell_wave_direction": current_swell_wave_direction,
            "swell_wave_period": current_swell_wave_period,
            "swell_wave_peak_period": current_swell_wave_peak_period,
            "secondary_swell_wave_height": current_secondary_swell_wave_height,
            "secondary_swell_wave_period": current_secondary_swell_wave_period,
            "secondary_swell_wave_direction": current_secondary_swell_wave_direction,
            "tertiary_swell_wave_height": current_tertiary_swell_wave_height,
            "tertiary_swell_wave_period": current_tertiary_swell_wave_period,
            "tertiary_swell_wave_direction": current_tertiary_swell_wave_direction,
            "sea_surface_temperature": current_sea_surface_temperature,
            "ocean_current_velocity": current_ocean_current_velocity,
            "ocean_current_direction": current_ocean_current_direction,
            "sea_level_height_msl": current_sea_level_height_msl
        }

        print(type(wave_data["wave_height"]))

        return wave_data

    def parse_content(self, data: dict) -> str:
        data["new_hash"]=self.new_hashes
        json_data = json.dumps(data)
        self.hash_scraped_data(json_data)
        
        if self.is_new_hash(self.url):
            self.publisher.publish("newdata.wave", data)
            self.save_scraped_data(data, "meteo_wave_data")
        
        self.publish_updated_hash()
        self.save_hash_data()

    def safe_get_value(self, current, index):
        """Safely get value from API, return None if not available"""
        try:
            return current.Variables(index).Value()
        except (struct.error, IndexError, AttributeError, TypeError):
            return None