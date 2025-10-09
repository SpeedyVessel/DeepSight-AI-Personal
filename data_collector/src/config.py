import os
from dotenv import load_dotenv, find_dotenv

# Load .env from repo root even when running from /src
load_dotenv(find_dotenv())

<<<<<<< HEAD
load_dotenv('data_collector/.env')
=======
>>>>>>> piracy_scraper
class Config:
    """
    Configuration Settings for the webscraper
    """

    # Timing / retries
    DELAY_MIN = float(os.getenv('WEB_SCRAPER_DELAY_MIN', 8))
    DELAY_MAX = float(os.getenv('WEB_SCRAPER_DELAY_MAX', 10))
    MAX_RETRIES = int(os.getenv('MAX_RETRIES', 3))
    TIMEOUT = int(os.getenv('TIMEOUT_SECONDS', 10))

    SCRAPE_INTERVAL_SECONDS = int(os.getenv('SCRAPE_INTERVAL_SECONDS', 600))
<<<<<<< HEAD
    OUTPUT_FORMAT = os.getenv('OUTPUT_FORMAT', 'both')
    BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    DATA_DIR = os.getenv('DATA_DIR', os.path.join(BASE_DIR, 'dev_output', 'webscraper_data'))
    LOG_DIR = os.getenv('LOG_DIR', os.path.join(BASE_DIR, 'dev_output', 'webscraper_logs'))
    LOG_FILE = os.path.join(LOG_DIR, 'webscraper.log')

    # Create directories if they don't exist
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(LOG_DIR, exist_ok=True)

    # RabbitMQ host
    RMQ_HOST = 'localhost'

=======

    # Output
    OUTPUT_FORMAT = os.getenv('OUTPUT_FORMAT', 'both')  # 'json' | 'text' | 'both'
    DATA_DIR = os.getenv('DATA_DIR') or 'output'
    LOG_DIR  = os.getenv('LOG_DIR')  or 'logs'
    LOG_FILE = os.path.join(LOG_DIR, 'webscraper.log')

    # HTTP identity (optional; falls back to a good default in the scraper)
    USER_AGENT = os.getenv(
        'USER_AGENT',
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
        '(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36'
    )

    # ONI WTS index page (the page we scrape for PDF links)
    ONI_WTS_INDEX_URL = os.getenv(
        'ONI_WTS_INDEX_URL',
        'https://www.oni.navy.mil/News/Shipping-Threat-Reports/'
    )
    ONI_WTS_BASE = os.getenv('ONI_WTS_BASE', 'https://www.oni.navy.mil')

    # (Only used if you later download PDFs; harmless to keep)
    ONI_PDF_DIR = os.getenv('ONI_PDF_DIR', os.path.join(DATA_DIR, 'oni_pdfs'))
>>>>>>> piracy_scraper
