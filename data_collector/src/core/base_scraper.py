import logging, json, time, random, requests, pika, sys, os, threading, queue
from pathlib import Path
from datetime import datetime, timezone
from src.config import Config
from abc import ABC, abstractmethod
from hashlib import blake2b
from typing import Any

class BaseScraper(ABC):
    def __init__(self, url, publisher, max_retries = None, scrape_interval=360):
        self.url = url
        self.publisher = publisher
        self.max_retries = max_retries 
        self.new_hashes = {}
        self.stored_hashes = {}
        self.location = {}
        self.request_queue = queue.Queue()
        self.logger = logging.getLogger(f"scraper.{self.__class__.__name__}")

    @abstractmethod
    def scrape_website(self) -> dict[str, Any]:
        '''retrieves data from website'''
        pass

    @abstractmethod
    def parse_content(self, data: dict) -> str:
        '''transforms data from website into a json string'''
        pass

    def scrape(self, message):
        # use Config value if no parameter is passed in.
        if self.max_retries is None:
            self.max_retries = Config.MAX_RETRIES
        location = []
        if  message:
            self.set_stored_hashes(message.get("stored_hashes"))
            location = message.get("location")
            self.set_location(location.get("lat"), location.get("lng"))
        else:
            self.set_stored_hashes({})
            self.set_location("25.000", "71.000")
            location = self.get_location()

        site_data = None

        for attempt in range(self.max_retries):
            try:
                # add a delay to scrape attempts to not overload the web server with our scrape attempts
                delay = random.uniform(Config.DELAY_MIN, Config.DELAY_MAX)
                self.logger.info(f"Waiting {delay:.2f} seconds before request...")
                time.sleep(delay)
                self.logger.info(f"Scraping {self.url} ...")
                site_data = self.scrape_website()
                break

            except requests.exceptions.RequestException as e:
                self.logger.error(f"Attempt {attempt + 1} failed: {e}")

        # TODO: updat success block, publish results, log success or failure. 
        if site_data:
            self.parse_content(site_data)
            self.logger.info(f"Scraping completed. Files saved")
        else:
            self.logger.error(f"Failed to scrape {self.url} after {self.max_retries} attempts")

    # Hashing helper functions
    
    def hash_scraped_data(self, data: str):
        '''Hashes a string value and stores it in new_hashes'''
        self.new_hashes[self.url] = blake2b(data.encode("utf-8")).hexdigest()

    def is_new_hash(self, href) -> bool:
        '''Compares the new hash to old hash retrieved from db'''
        if href not in self.stored_hashes:
            return True
        new = self.new_hashes.get(href)
        old = self.stored_hashes.get(href)
        is_new = new[0] != old[0]
        self.logger.info(f"This is a new hash: {is_new}")
        return is_new
    
    def validate_hash(self, value: str, label="hash") -> str:
        if not isinstance(label, str):
            raise TypeError("Key must be a string")
        
        if not isinstance(value, str):
            raise TypeError("Hash must be a string")
        
        if len(value) != 128:
            raise ValueError(f"Blake2B hash must be a 128 characters, got {len(value)}")
        
        try:
            int(value, 16)
        except ValueError: 
            raise ValueError(f"Hash must be a hexidecimal got: {value}")
        
        return value
    
    # getters/setters
    def get_new_hashes(self) -> dict:
        return self.new_hashes
    
    def set_new_hash(self, n_hash: str):        
        self.new_hashes[self.url] = self.validate_hash(n_hash)

    def get_stored_hashes(self) -> dict:
        return self.stored_hashes
    
    def set_stored_hashes(self, s_hash: dict[str, str]):
        hashes_from_db = s_hash

        for key, hash_value in hashes_from_db.items():
            self.stored_hashes[key] = self.validate_hash(hash_value, key)
    
    def get_location(self) -> list[str, str]:
        return self.location
    
    def set_location(self, lat: str, lng: str):
        try:
            lat_val = float(lat)
            lng_val = float(lng)
        except ValueError:
            raise ValueError(f"Latitude and Longitude must be floats. Got {lat}, {lng}")
        
        if not -90 <= lat_val <= 90:
            raise ValueError(f"Latitude must be between -90 and 90, got {lat_val}")
        if not -180 <= lng_val <= 180:
            raise ValueError(f"Longitude must be between -180 and 180. got {lng_val}")
        
        self.location = [lat, lng]    
    
    # RMQ producers   
    def publish_site_data(self, site_data: dict[str, Any]):
        self.publisher.publish("data.scraped", site_data)
        self.logger.info("Published website data")

    def publish_updated_hash(self):
        self.publisher.publish("hash.updated", self.get_new_hashes())
        self.logger.info("Published new hashes")

    # Spawn worker threads 
    def start(self):
        self.thread = threading.Thread(target=self._run, daemon=False)
        self.thread.start()
    
    def handle_message(self, message):
        self.request_queue.put(message)

    def _run(self):
        last_scheduled = time.time()

        while True:
            time_until_next = (Config.SCRAPE_INTERVAL_SECONDS) - (time.time() - last_scheduled)

            try:
<<<<<<< HEAD
                message = self.request_queue.get(timeout=max(0, time_until_next))
                self.scrape(message)
            except queue.Empty:
                self.scrape(None)
                last_scheduled = time.time() 
=======
                # add a delay to scrape attempts to not overload the web server with our scrape attempts
                delay = random.uniform(Config.DELAY_MIN, Config.DELAY_MAX)
                self.logger.info(f"Waiting {delay:.2f} seconds before request...")
                time.sleep(delay)
                self.logger.info(f"Scraping {self.url} ...")
                site_data = self.scrape_website(52.52, 13.41)

                break
            except requests.exceptions.RequestException as e:
                self.logger.error(f"Attempt {attempt + 1} failed: {e}")

        # TODO: updat success block, publish results, log success or failure. 
        if site_data:
            self.publish_updated_hash()
            self.publish_site_data(site_data)
            self.parse_content(site_data)
            self.logger.info(f"Scraping completed. Files saved")
        else:
            self.logger.error(f"Failed to scrape {self.url} after {self.max_retries} attempts")

    #TODO: do we need this method?
    def build_data_dict(self, site_data) -> dict[str, Any]:
        base_data = {
                'url': self.url,
                'scraped_at': datetime.now(timezone.utc).isoformat()
            }
        result = {**base_data, **site_data}
        return result
>>>>>>> beyza_10-26

    #TODO: remove these 2 save methods, only for dev printout
    def save_scraped_data(self, web_data: dict, href: str, base_filename="scraped_data"):
        """
        Save scraped data to files in the configured format(s).

        Args:
            data (dict): The scraped data to save
            base_filename (str): Base filename without extension or timestamp

        Returns:
            list: Paths of saved files
        """

        # using utc for consistency
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

        # array for multiple report types
        saved_files = []

        # format json report if requested
        if Config.OUTPUT_FORMAT in ['json', 'both']:
            # format json file path
            json_path = Path(Config.DATA_DIR) / f"{base_filename}_{href}.json"

            # with open() as f handles files and closes automatically even if json.dump fails
            # 'w' sets write mode, it will overwrite an existing file or create a new file
            # utf-8 handles symbols and international characters
            with open(json_path, 'w', encoding='utf-8') as f:
                # json.dump converts Python objects into JSON format
                # indent=2 for readable format, ensure_ascii=False allows international characters
                json.dump(web_data, f, indent=2, ensure_ascii=False)
            saved_files.append(str(json_path))
            self.logger.info(f"JSON data saved to {json_path}")

        # format text report if requested
        if Config.OUTPUT_FORMAT in ['text', 'both']:
            txt_path = Path(Config.DATA_DIR) / f"{base_filename}_{timestamp}.txt"
            with open(txt_path, 'w', encoding='utf-8') as f:
                # Creates a title section of the text file
                f.write(f"Scraped Data Report\n{'='*50}\n")
                f.write(f"URL: {web_data.get('url', 'Unknown')}\n")
                f.write(f"Title: {web_data.get('title', 'No title')}\n")
                # data.get('scraped_at', 'Unknown') allows safe access to our data dictionary,
                # protects our access if the 'scraped_at' key doesn't exist
                f.write(f"Scraped at: {web_data.get('scraped_at', 'Unknown')}\n\n")
            saved_files.append(str(txt_path))
            self.logger.info(f"Text report saved to {txt_path}")
    
        return saved_files
    
    def save_hash_data(self):
        json_path = Path(Config.DATA_DIR) / "hash_data.json"
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(self.new_hashes, f, indent=2, ensure_ascii=False)
        
        self.logger.info(f"Hash data saved to {json_path}")
