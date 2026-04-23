import logging, json, time, random, requests, pika, sys, os, threading, queue, mgrs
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
        self.new_hash = None
        self.stored_hash = None
        self.lat = None
        self.lng = None
        self.grid = None
        self.request_queue = queue.Queue()
        self.response_key = f"scraper.hash.{id(self)}"
        self.logger = logging.getLogger(f"Data_Collector.{self.__class__.__name__}")
        self.curr_request = None
        

    # Modified the return type so the scraper getting the Geodatabase will work (it returns a list of dicts)
    @abstractmethod
    def scrape_website(self) -> dict[str, Any] | list[dict[str, Any]]:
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
        
        if  message:
            grid = message.get('grid')
            self.set_grid(grid)
            self.logger.info(f'Collecting data for grid: {self.get_grid()}')
            self.curr_request = message.get('request_id')
            lat, lng = self.grid_to_latlng(grid)
            self.set_lat(lat)
            self.set_lng(lng)

            s_hashes = message.get("stored_hashes")
            if s_hashes:
                self.set_stored_hashes(message.get("stored_hashes"))
                

        site_data = None
        if self.grid is None:
            self.logger.info('No grid set, skipping scrape')
            return
        
        self.publish_hash_request()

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

        # added loop here to loop through list of dictionaries (each dict being a piracy incident) scraped from NGA
        # otherwise parse_content will run as normal (no loop)
        if site_data is not None:
            items = site_data if isinstance(site_data, list) else [site_data]

            self.on_batch_hash(items)
            for incident in items:
                self.parse_content(incident)
            self.logger.info(f"Scraping completed.")
        else:
            self.logger.error(f"Failed to scrape {self.url} after {self.max_retries} attempts")

    # hashes entire dataset as one blob needs logic in individual scraper (runs once)
    def on_batch_hash(self, items):
        pass

# Hashing helper functions
    
    def hash_scraped_data(self, data: str):
        '''Hashes a string value and stores it in new_hashes'''
        self.set_new_hash(blake2b(data.encode("utf-8")).hexdigest())

    def is_new_hash(self) -> bool:
        '''Compares the new hash to old hash retrieved from db'''
        if self.stored_hash is None:
            return True
        new = self.get_new_hash()
        old = self.get_stored_hash()
        self.logger.info(f'\nNew hash: {self.new_hash}\nOld hash: {self.stored_hash}')
        is_new = new != old
        self.logger.info(f"This is a new hash:\n{is_new}")
        # TODO should be 'return is_new' but I think we need to depend on the RAG module when we spin up
        # because our first message is ignored.
        return is_new
    
    def validate_hash(self, value: str) -> str:   
        self.logger.debug(f'Hash is a: {type(value)}')     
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
    def get_new_hash(self) -> str:
        return self.new_hash
    
    def set_new_hash(self, n_hash: str):
        self.new_hash = self.validate_hash(n_hash)

    def get_stored_hash(self) -> str:
        return self.stored_hash
    
    def set_stored_hashes(self, s_hash):
        self.stored_hash = self.validate_hash(s_hash)

    def get_grid(self):
        return self.grid
    
    def set_grid(self, grid):
        self.grid = grid
    
    def get_lat(self):
        return self.lat
    
    def set_lat(self, lat: str):
        try:
            lat_val = float(lat)
        except ValueError:
            raise ValueError(f"Latitude must be float. Got {lat}")
        if not -90 <= lat_val <= 90:
            raise ValueError(f"Latitude must be between -90 and 90, got {lat}")
        self.lat = lat_val
    
    def get_lon(self):
        return self.lng
    
    def set_lng(self, lng: str):
        try:
            lon_val = float(lng)
        except ValueError:
            raise ValueError(f"Longitude must be float. Got {lng}")
        if not -180 <= lon_val <= 180:
            raise ValueError(f"Longitude must be between -180 and 180. got {lng}")
        self.lng = lng
    
    # RMQ producers   
    def publish_site_data(self, site_data: dict[str, Any]):
        self.publisher.publish("rag.parse", site_data, priority=1)

    def publish_site_data_threat(self, site_data: dict[str, Any]):
        self.publisher.publish("rag.threat_classify", site_data, priority=1)

    def publish_updated_hash(self):
        message = {
            'url': self.url,
            'hash': self.get_new_hash(),
            'grid': self.grid,
            'reply_to': self.response_key
        }
        if self.curr_request:
            message['request_id'] = self.curr_request

        self.publisher.publish("hash.store", message)


    def publish_hash_request(self):
        self.logger.info(f"Grid is: {self.grid} and is type: {type(self.grid)}")
        message = {
            'url': self.url,
            'grid': self.grid,
            'reply_to': self.response_key
        }
        self.publisher.publish('hash.request', message)

    def handle_hash_response(self, message):
        self.logger.info(f" [x] Received hashes from data_processor: \n Message type: {type(message)}")
        hash_value = message.get('hash')  # Could be None if not found
        self.logger.info(f"Received stored hash - hash is type: {type(hash_value)}")
        if hash_value:
            self.stored_hash = self.validate_hash(hash_value)
        else:
            self.stored_hash = None
            self.logger.info("No stored hash found - first scrape for this location")

    # Spawn worker threads 
    def start(self):
        self.thread = threading.Thread(target=self._run, daemon=False)
        self.thread.start()
    
    # Put a webscrape request into a worker threads queue
    def handle_message(self, message):
        self.logger.info(f" [x] Received scraping request. Message:\n{message}")
        self.request_queue.put(message)

    def _run(self):
        last_scheduled = time.time() - Config.SCRAPE_INTERVAL_SECONDS

        while True:
            time_until_next = (Config.SCRAPE_INTERVAL_SECONDS) - (time.time() - last_scheduled)

            try:
                message = self.request_queue.get(timeout=max(0, time_until_next))
                self.scrape(message)
            except queue.Empty:
                try:
        # Test connection health
                    self.publisher.connection.process_data_events()
                except:
                    # Connection dead, reconnect
                    self.logger.info("Reconnecting publisher before scheduled scrape")
                    self.publisher.connect()
                if self.grid is not None:
                    self.scrape(None)
                last_scheduled = time.time()
    
    def latlng_to_mgrs(self, latitude: float, longitude: float, precision: int = 4) -> str:
        """
        Convert latitude/longitude to MGRS grid reference.
        
        Args:
            latitude: Latitude in decimal degrees (-90 to 90)
            longitude: Longitude in decimal degrees (-180 to 180)
            precision: Number of digits for easting/northing (default 5 = 1m precision)
                      5 = 1m, 4 = 10m, 3 = 100m, 2 = 1km, 1 = 10km
        
        Returns:
            MGRS grid reference string (e.g., '18SUJ2348306479')
        
        Example:
            >>> latlon_to_mgrs(40.7128, -74.0060)
            '18TWL8308201412'
        """
        converter = mgrs.MGRS()
        mgrs_string = converter.toMGRS(latitude, longitude, MGRSPrecision=precision)
        self.logger.info(f"latlon_to_mgrs is returning type: {type(mgrs_string)}")
    
        return mgrs_string

    def grid_to_latlng(self, mgrs_string: str) -> tuple[float, float]:
        """
        Convert MGRS grid reference to latitude/longitude.

        Args:
            mgrs_string: MGRS coordinate string (e.g., '18SUJ2348306479')

        Returns:
            Tuple of (latitude, longitude) in decimal degrees

        Example:
            >>> mgrs_to_latlon('18TWL8308201412')
            (40.71282069749855, -74.00600192862945)
        """
        try:
            # Remove ALL whitespace (including non-breaking spaces, tabs, etc)
            mgrs_clean = ''.join(mgrs_string.split()).upper()
            self.logger.info(f"MGRS cleaned: '{mgrs_string}' -> '{mgrs_clean}'")

            # Validate basic MGRS format (should be alphanumeric)
            if not mgrs_clean.isalnum():
                raise ValueError(f"Invalid MGRS format: contains non-alphanumeric characters")

            # MGRS should be at least 5 characters (grid zone + 2-letter grid square)
            if len(mgrs_clean) < 5:
                raise ValueError(f"Invalid MGRS format: too short (minimum 5 characters)")

            converter = mgrs.MGRS()
            lat, lon = converter.toLatLon(mgrs_clean.encode())

            self.logger.info(f"Converted {mgrs_clean} to ({lat}, {lon})")
            return lat, lon

        except Exception as e:
            self.logger.error(f"Failed to convert MGRS '{mgrs_string}' to lat/lon: {e}")
            raise ValueError(f"Invalid MGRS coordinate: {mgrs_string}") from e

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
            self.logger.info(f"JSON data saved to: {json_path}")

        # format text report if requested
        if Config.OUTPUT_FORMAT in ['text', 'both']:
            txt_path = Path(Config.DATA_DIR) / f"{base_filename}_{timestamp}.txt"
            with open(txt_path, 'w', encoding='utf-8') as f:
                # Creates a title section of the text file
                f.write(f"Scraped Data Report\n{'='*50}\n")
                # data.get('scraped_at', 'Unknown') allows safe access to our data dictionary,
                # protects our access if the 'scraped_at' key doesn't exist
                for key, value in web_data.items():
                    f.write(f'"{key}": "{value}"\n')
            saved_files.append(str(txt_path))
            self.logger.info(f"Text report saved to: {txt_path}")
    
        return saved_files
    
    def save_hash_data(self):
        json_path = Path(Config.DATA_DIR) / "hash_data.json"
        with open(json_path, 'a', encoding='utf-8') as f:
            f.write(json.dumps(self.new_hash) + '\n')
        
        self.logger.info(f"Hash data saved to: {json_path}")

