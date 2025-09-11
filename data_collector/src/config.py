import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    DELAY_MIN = float(os.getenv('WEB_SCRAPER_DELAY_MIN', 8))
    DELAY_MAX = float(os.getenv('WEB_SCRAPER_DELAY_MAX', 10))
    MAX_RETRIES = int(os.getenv('MAX_RETRIES', 3))
    TIMEOUT = int(os.getenv('TIMEOUT_SECONDS', 10))
    OUTPUT_FORMAT = os.getenv('OUTPUT_FORMAT', 'both')
    DATA_DIR = os.getenv('DATA_DIR', '/app/storage/webdata')

    SCRAPE_INTERVAL_SECONDS = int(os.getenv('SCRAPE_INTERVAL_SECONDS', 600))
    
    # Ensure data directory exists
    os.makedirs(DATA_DIR, exist_ok=True)
