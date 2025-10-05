import logging
import json
import time
import random
import requests
from bs4 import BeautifulSoup
from pathlib import Path
from datetime import datetime, timezone
from .config import Config
from urllib.parse import urljoin
from abc import ABC, abstractmethod
from hashlib import blake2b
from typing import Any

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(Config.LOG_FILE),
        logging.StreamHandler(),
    ]
)
#TODO: recomment code and write readme.md for others to use
class BaseScraper(ABC):
    def __init__(self, url, max_retries = None, scrape_interval=None):
        self.url = url
        self.max_retries = max_retries
        self.scrape_interval = scrape_interval
        self.new_hashes = {}
        self.stored_hashes = {}
        self.json_list = []


        self.logger = logging.getLogger(f"scraper.{self.__class__.__name__}")

    #TODO: determin return type
    @abstractmethod
    def scrape_website(self) -> list[str]:
        pass

    @abstractmethod
    def parse_content(self) -> dict[str, Any]:
        pass

    #TODO: do we need this method?
    def build_data_dict(self, site_data) -> dict[str, Any]:
        base_data = {
                'url': self.url,
                'scraped_at': datetime.now(timezone.utc).isoformat()
            }
        result = {**base_data, **site_data}
        return result
    
    @abstractmethod
    def hash_scraped_data(self, data) -> str:
        pass

    def is_new_hash(self, href) -> bool:
        if href not in self.stored_hashes:
            return True
        new = self.new_hashes.get(href)
        old = self.stored_hashes.get(href)
        return new[0] != old[0] 
    
    #TODO: remove these 2 save methods, only for dev printout
    def save_scraped_data(self, web_data, base_filename="scraped_data"):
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
            json_path = Path(Config.DATA_DIR) / f"{base_filename}_{timestamp}.json"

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

        
    #TODO: these methods will be for RMQ broker    
    def publish_site_data(self):
        pass

    def publish_updated_hash(self):
        pass

    def receive_stored_hashes(self):
        pass

    #TODO: refactor this once methods are done
    def scrape(self):
        # use Config value if no parameter is passed in.
        if self.max_retries is None:
            self.max_retries = Config.MAX_RETRIES
        
        # self.stored_hashes = self.receive_stored_hashes()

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
            # self.publish_updated_hash()
            # self.publish_site_data(site_data)
            self.logger.info(f"Scraping completed. Files saved")
        else:
            self.logger.error(f"Failed to scrape {self.url} after {self.max_retries} attempts")
