import requests
from bs4 import BeautifulSoup
import time
import random
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from config import Config

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('./storage/logs/webscraper.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

def scrape_with_retry(url, max_retries=None):
    if max_retries is None:
        max_retries = Config.MAX_RETRIES
        
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
    }
    
    for attempt in range(max_retries):
        try:
            delay = random.uniform(Config.DELAY_MIN, Config.DELAY_MAX)
            logger.info(f"Waiting {delay:.2f} seconds before request...")
            time.sleep(delay)
            
            response = requests.get(url, headers=headers, timeout=Config.TIMEOUT)
            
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
    """Save data based on configuration"""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    
    saved_files = []
    
    if Config.OUTPUT_FORMAT in ['json', 'both']:
        json_path = Path(Config.DATA_DIR) / f"{base_filename}_{timestamp}.json"
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        saved_files.append(str(json_path))
        logger.info(f"JSON data saved to {json_path}")
    
    if Config.OUTPUT_FORMAT in ['text', 'both']:
        txt_path = Path(Config.DATA_DIR) / f"{base_filename}_{timestamp}.txt"
        with open(txt_path, 'w', encoding='utf-8') as f:
            f.write(f"Scraped Data Report\n{'='*50}\n")
            f.write(f"URL: {data.get('url', 'Unknown')}\n")
            f.write(f"Title: {data.get('title', 'No title')}\n")
            f.write(f"Scraped at: {data.get('scraped_at', 'Unknown')}\n\n")
            # Add more formatting as needed
        saved_files.append(str(txt_path))
        logger.info(f"Text report saved to {txt_path}")
    
    return saved_files

if __name__ == "__main__":
    while True:
        logger.info("Starting web scraper...")

        url = "https://www.metoc.navy.mil/"
        response = scrape_with_retry(url)

        if response:
            soup = BeautifulSoup(response.content, 'html.parser')

            # Your comprehensive data extraction here
            scraped_data = {
                'url': url,
                'scraped_at': datetime.now().isoformat(),
                'title': soup.title.text.strip() if soup.title else "No title found",
                # Add your extraction logic
            }

            # Save the data
            saved_files = save_scraped_data(scraped_data)
            logger.info(f"Scraping completed. Files saved: {saved_files}")

        else:
            logger.error("Scraping failed completely")
        
        print("Waiting 10 minutes before next scrape...")
        logger.info("live reload is working")
        logger.info(f"Waiting {Config.SCRAPE_INTERVAL_SECONDS} seconds before next scrape...")
        time.sleep(Config.SCRAPE_INTERVAL_SECONDS)
