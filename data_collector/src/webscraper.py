import requests
from bs4 import BeautifulSoup
import time
import random
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from data_collector.config import Config

# logging setup
# docs.python.org/3/howto/logging.html
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(Config.LOG_FILE),
        logging.StreamHandler(),
    ]
)
logger = logging.getLogger(__name__)


def scrape_website(url, max_retries=None):
    """
    Attempt to scrape a website
    
    Args:
        url (str): The URL to scrape
        max_retries (int, optional): Maximum retry attempts. Uses Config.MAX_RETRIES if None.
        
    Returns:
        requests.Response: HTTP response object if successful
        None: If all retry attempts fail
        
    Raises:
        None: Function handles all exceptions internally and logs errors
    """

    # use Config value if no parameter is passed in. 
    if max_retries is None:
        max_retries = Config.MAX_RETRIES
        
    # Set headers to mimic a real browser, helps to avoid bot detection.
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }
    
    for attempt in range(max_retries):
        try:
            # add a delay to scrape attempts to not overload the web server with our scrape attempts
            delay = random.uniform(Config.DELAY_MIN, Config.DELAY_MAX)
            logger.info(f"Waiting {delay:.2f} seconds before request...")
            time.sleep(delay)
            
            # response from website
            response = requests.get(url, headers=headers, timeout=Config.TIMEOUT)
            
            # handle successful response or retry
            if response.status_code == 200:
                logger.info(f"Successfully scraped {url}")
                return response
            else:
                logger.warning(f"Attempt {attempt + 1}: Status {response.status_code}")
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Attempt {attempt + 1} failed: {e}")
    
    logger.error(f"Failed to scrape {url} after {max_retries} attempts")
    return None

def save_scraped_data(data, base_filename="scraped_data"):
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
        logger.info(f"JSON data saved to {json_path}")
    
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
        logger.info(f"Text report saved to {txt_path}")
    
    return saved_files

if __name__ == "__main__":
    """
    runs continuous scraping loop, only when called directly
    """
    # if __name__ == "__main__" forces this to be called explicitly, otherwise this script
    # would run automatically if this module was imported.  
    while True:
        logger.info("Starting web scraper...")

        # target website to scrape
        # TODO: extend this to multiple websites
        url = "https://www.metoc.navy.mil/"
        response = scrape_website(url)

        # process response if scraping was successful
        if response:
            # parse content with Beautiful soup
            # https://beautiful-soup-4.readthedocs.io/en/latest/#getting-help
            soup = BeautifulSoup(response.content, 'html.parser')

            # build our data dicionary
            scraped_data = {
                'url': url,
                'scraped_at': datetime.now(timezone.utc).isoformat(),
                'title': soup.title.text.strip() if soup.title else "No title found",
                # TODO: add extraction logic for websites, update save_scraped_data as needed
            }

            # Save the data
            saved_files = save_scraped_data(scraped_data)
            logger.info(f"Scraping completed. Files saved: {saved_files}")

        else:
            logger.error("Scraping failed completely")
        
        logger.info(f"Waiting {Config.SCRAPE_INTERVAL_SECONDS} seconds before next scrape...")
        time.sleep(Config.SCRAPE_INTERVAL_SECONDS)
