<<<<<<< HEAD
import openmeteo_requests, pandas as pd, requests_cache, json
=======
import openmeteo_requests
import pandas as pd
import requests_cache
import json
from datetime import datetime
>>>>>>> beyza_10-26
from retry_requests import retry
from ..base_scraper import BaseScraper

class Meteo_api_wrapper(BaseScraper):
	def __init__(self, publisher):
		super().__init__("https://api.open-meteo.com/v1/forecast", publisher)
		# Setup the Open-Meteo API client with cache and retry on error
		self.cache_session = requests_cache.CachedSession('.cache', expire_after = 3600)
		self.retry_session = retry(self.cache_session, retries = 5, backoff_factor = 0.2)
		self.openmeteo = openmeteo_requests.Client(session = self.retry_session)
		# Make sure all required weather variables are listed here
		# The order of variables in hourly or daily is important to assign them correctly below
		self.params = {
			"latitude": 52.52,
			"longitude": 13.41,
			"hourly": ["temperature_2m", "apparent_temperature", "precipitation_probability", "precipitation", "pressure_msl", "surface_pressure", "visibility", "wind_speed_10m", "wind_speed_80m", "wind_speed_120m", "wind_speed_180m", "wind_direction_10m", "wind_direction_80m", "wind_direction_120m", "wind_direction_180m", "wind_gusts_10m"],
			"forecast_days": 1,
			"wind_speed_unit": "kn",
			"temperature_unit": "fahrenheit",
			"precipitation_unit": "inch"
		}

	def scrape_website(self) -> dict:
		location = self.get_location()
		self.params["latitude"]=location[0]
		self.params["longitude"]=location[1]
		
		responses = self.openmeteo.weather_api(self.url, params=self.params)

		# Process first location. Add a for-loop for multiple locations or weather models
		response = responses[0]
		print(f"Coordinates: {response.Latitude()}°N {response.Longitude()}°E")
		print(f"Elevation: {response.Elevation()} m asl")
		print(f"Timezone difference to GMT+0: {response.UtcOffsetSeconds()}s")

		# Process hourly data. The order of variables needs to be the same as requested.
		hourly = response.Hourly()
		hourly_temperature_2m = hourly.Variables(0).ValuesAsNumpy()
		hourly_apparent_temperature = hourly.Variables(1).ValuesAsNumpy()
		hourly_precipitation_probability = hourly.Variables(2).ValuesAsNumpy()
		hourly_precipitation = hourly.Variables(3).ValuesAsNumpy()
		hourly_pressure_msl = hourly.Variables(4).ValuesAsNumpy()
		hourly_surface_pressure = hourly.Variables(5).ValuesAsNumpy()
		hourly_visibility = hourly.Variables(6).ValuesAsNumpy()
		hourly_wind_speed_10m = hourly.Variables(7).ValuesAsNumpy()
		hourly_wind_speed_80m = hourly.Variables(8).ValuesAsNumpy()
		hourly_wind_speed_120m = hourly.Variables(9).ValuesAsNumpy()
		hourly_wind_speed_180m = hourly.Variables(10).ValuesAsNumpy()
		hourly_wind_direction_10m = hourly.Variables(11).ValuesAsNumpy()
		hourly_wind_direction_80m = hourly.Variables(12).ValuesAsNumpy()
		hourly_wind_direction_120m = hourly.Variables(13).ValuesAsNumpy()
		hourly_wind_direction_180m = hourly.Variables(14).ValuesAsNumpy()
		hourly_wind_gusts_10m = hourly.Variables(15).ValuesAsNumpy()

		# Create date range and convert to list of strings
		date_range = pd.date_range(
		    start = pd.to_datetime(hourly.Time(), unit = "s", utc = True),
		    end = pd.to_datetime(hourly.TimeEnd(), unit = "s", utc = True),
		    freq = pd.Timedelta(seconds = hourly.Interval()),
		    inclusive = "left"
		)

		hourly_data = {
			"url": self.url,
			"scraped_timestamp": datetime.utcnow().strftime('%Y%m%d_%H%M%S'),
			"date": date_range.astype(str).tolist()}

		hourly_data["temperature_2m"] = hourly_temperature_2m.tolist()
		hourly_data["apparent_temperature"] = hourly_apparent_temperature.tolist()
		hourly_data["precipitation_probability"] = hourly_precipitation_probability.tolist()
		hourly_data["precipitation"] = hourly_precipitation.tolist()
		hourly_data["pressure_msl"] = hourly_pressure_msl.tolist()
		hourly_data["surface_pressure"] = hourly_surface_pressure.tolist()
		hourly_data["visibility"] = hourly_visibility.tolist()
		hourly_data["wind_speed_10m"] = hourly_wind_speed_10m.tolist()
		hourly_data["wind_speed_80m"] = hourly_wind_speed_80m.tolist()
		hourly_data["wind_speed_120m"] = hourly_wind_speed_120m.tolist()
		hourly_data["wind_speed_180m"] = hourly_wind_speed_180m.tolist()
		hourly_data["wind_direction_10m"] = hourly_wind_direction_10m.tolist()
		hourly_data["wind_direction_80m"] = hourly_wind_direction_80m.tolist()
		hourly_data["wind_direction_120m"] = hourly_wind_direction_120m.tolist()
		hourly_data["wind_direction_180m"] = hourly_wind_direction_180m.tolist()
		hourly_data["wind_gusts_10m"] = hourly_wind_gusts_10m.tolist()

		hourly_dataframe = pd.DataFrame(data = hourly_data)
		return hourly_data
	
	def parse_content(self, data: dict) -> str:
		data["new_hash"]=self.new_hashes
		json_data = json.dumps(data)
		self.hash_scraped_data(json_data)
		
		if self.is_new_hash(self.url):
<<<<<<< HEAD
			self.publish_site_data(data)
		
		self.publish_updated_hash()
		self.save_hash_data()
=======
			self.logger.info("XXXXXXXXXXXXXXXXXXXXPublishing Data to DB via RMQXXXXXXXXXXXXXXXXXXXXXXXXX")
			self.publish_site_data(json_data)
			self.publish_updated_hash()
>>>>>>> beyza_10-26
			
