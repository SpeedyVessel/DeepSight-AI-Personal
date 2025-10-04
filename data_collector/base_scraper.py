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
from playwright.sync_api import sync_playwright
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


        self.logger = logging.getLogger(f"scraper.{self.__class__.__name__}")

    #TODO: determin return type
    @abstractmethod
    def scrape_website(self):
        pass

    @abstractmethod
    def parse_content(self) -> dict[str, Any]:
        pass

    def build_data_dict(self) -> dict[str, Any]:
        base_data = {
                'url': self.url,
                'scraped_at': datetime.now(timezone.utc).isoformat()
            }
        site_data = self.parse_content()
        result = {**base_data, **site_data}
        return result

    def hash_scraped_data(self, data) -> str:
        return blake2b(data).hexdigest()

    def is_new_hash(self, href) -> bool:
        if href not in self.stored_hashes:
            return True
        new = self.new_hashes.get(href)
        old = self.stored_hashes.get(href)
        return new[0] != old[0] 

    def save_scraped_data(self, data, base_filename="scraped_data"):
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
                json.dump(data, f, indent=2, ensure_ascii=False)
            saved_files.append(str(json_path))
            self.logger.info(f"JSON data saved to {json_path}")

        # format text report if requested
        if Config.OUTPUT_FORMAT in ['text', 'both']:
            txt_path = Path(Config.DATA_DIR) / f"{base_filename}_{timestamp}.txt"
            with open(txt_path, 'w', encoding='utf-8') as f:
                # Creates a title section of the text file
                f.write(f"Scraped Data Report\n{'='*50}\n")
                f.write(f"URL: {data.get('url', 'Unknown')}\n")
                f.write(f"Title: {data.get('title', 'No title')}\n")
                # data.get('scraped_at', 'Unknown') allows safe access to our data dictionary,
                # protects our access if the 'scraped_at' key doesn't exist
                f.write(f"Scraped at: {data.get('scraped_at', 'Unknown')}\n\n")
            saved_files.append(str(txt_path))
            self.logger.info(f"Text report saved to {txt_path}")
    
        return saved_files
    
        

    #TODO: refactor this once methods are done
    def scrape(self):
        # use Config value if no parameter is passed in.
        if self.max_retries is None:
            self.max_retries = Config.MAX_RETRIES

        for attempt in range(self.max_retries):
            try:
                # add a delay to scrape attempts to not overload the web server with our scrape attempts
                delay = random.uniform(Config.DELAY_MIN, Config.DELAY_MAX)
                self.logger.info(f"Waiting {delay:.2f} seconds before request...")
                time.sleep(delay)

                self.logger.info(f"Scraping {self.url} ...")
                self.scrape_website()

            except requests.exceptions.RequestException as e:
                self.logger.error(f"Attempt {attempt + 1} failed: {e}")


        
        response = self.scrape_website()

        # process response if scraping was successful
        if response:
            # parse content with Beautiful soup
            # https://beautiful-soup-4.readthedocs.io/en/latest/#getting-help
            soup = BeautifulSoup(response.content, 'html.parser')
            # print(soup.prettify())
            scraped_data = self.build_data_dict(soup)
            saved_files = self.save_scraped_data(scraped_data)
            self.logger.info(f"Scraping completed. Files saved: {saved_files}")
            return response
        else:
            self.logger.error(f"Failed to scrape {self.url} after {self.max_retries} attempts")
