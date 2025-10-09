import requests
from bs4 import BeautifulSoup
import time
import random
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from config import Config
from playwright.sync_api import sync_playwright 

# logging setup (same as your classmate)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(Config.LOG_FILE),
        logging.StreamHandler(),
    ]
)
logger = logging.getLogger(__name__)

# --- minimal additions to help with 403s (still only 'requests') ---
SESSION = requests.Session()

_UAS = [
    ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
     "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"),
    ("Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) "
     "Gecko/20100101 Firefox/125.0"),
    ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
     "(KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36"),
    ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
     "(KHTML, like Gecko) Edg/124.0.0.0 Safari/537.36"),
]

def _browser_headers():
    # If Config.USER_AGENT exists, use it; else rotate a realistic UA
    ua = getattr(Config, "USER_AGENT", "") or random.choice(_UAS)
    return {
        'User-Agent': ua,
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.9',
        'Accept-Encoding': 'gzip, deflate, br',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1',
        'Cache-Control': 'no-cache',
        'Pragma': 'no-cache',
        'Referer': random.choice([
            'https://www.oni.navy.mil/',
            'https://www.oni.navy.mil/News/',
            'https://www.oni.navy.mil/News/Shipping-Threat-Reports/',
        ]),
    }

def _sleep_with_jitter(base_min, base_max, backoff_factor=1.0):
    delay = random.uniform(base_min, base_max) * backoff_factor
    logger.info(f"Waiting {delay:.2f} seconds before request...")
    time.sleep(delay)

def _prewarm_session():
    # best-effort hits to pick up cookies/CDN flags
    try:
        for warm_url in [
            "https://www.oni.navy.mil/",
            "https://www.oni.navy.mil/robots.txt",
            "https://www.oni.navy.mil/News/",
        ]:
            _sleep_with_jitter(1.5, 3.0)
            r = SESSION.get(warm_url, headers=_browser_headers(),
                            timeout=Config.TIMEOUT, allow_redirects=True)
            logger.info(f"Prewarm {warm_url} -> HTTP {r.status_code}")
    except requests.RequestException as e:
        logger.warning(f"Prewarm failed (non-fatal): {e}")

def scrape_website(url, max_retries=None):
    """
    Attempt to scrape a website with polite delays and stronger headers.
    Returns requests.Response or None.
    """
    if max_retries is None:
        max_retries = Config.MAX_RETRIES

    _prewarm_session()
    backoff = 1.0

    for attempt in range(1, max_retries + 1):
        try:
            _sleep_with_jitter(Config.DELAY_MIN, Config.DELAY_MAX, backoff_factor=backoff)

            # cache-buster helps some edge caches
            sep = '&' if '?' in url else '?'
            url_busted = f"{url}{sep}_={int(time.time()*1000)}"

            response = SESSION.get(
                url_busted,
                headers=_browser_headers(),
                timeout=Config.TIMEOUT,
                allow_redirects=True
            )

            if response.status_code == 200:
                logger.info(f"Successfully scraped {url}")
                return response

            logger.warning(f"Attempt {attempt}: Status {response.status_code}")
            if response.status_code in (403, 429):
                backoff = min(backoff * 1.8, 6.0)
                continue

        except requests.exceptions.RequestException as e:
            logger.error(f"Attempt {attempt} failed: {e}")
            backoff = min(backoff * 1.5, 6.0)

    logger.error(f"Failed to scrape {url} after {max_retries} attempts")
    return None

def save_scraped_data(data, base_filename="scraped_data"):
    """
    Save scraped data to files in the configured format(s).
    (same structure as your teammate, with extra fields if present)
    """
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    saved_files = []

    Path(Config.DATA_DIR).mkdir(parents=True, exist_ok=True)

    if Config.OUTPUT_FORMAT in ['json', 'both']:
        json_path = Path(Config.DATA_DIR) / f"{base_filename}_{timestamp}.json"
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        saved_files.append(str(json_path))
        logger.info(f"JSON data saved to {json_path}")

    if Config.OUTPUT_FORMAT in ['text', 'both']:
        txt_path = Path(Config.DATA_DIR) / f"{base_filename}_{timestamp}.txt"
        with open(txt_path, 'w', encoding='utf-8') as f:
            f.write(f"Scraped Data Report\n{'='*60}\n")
            f.write(f"URL: {data.get('url', 'Unknown')}\n")
            f.write(f"Title: {data.get('title', 'No title')}\n")
            f.write(f"Scraped at: {data.get('scraped_at', 'Unknown')}\n")
            # If we found PDF links, list a few
            links = data.get('pdf_links') or []
            if links:
                f.write(f"\nFound PDF links: {len(links)}\n")
                for i, u in enumerate(links[:15], start=1):
                    f.write(f"  [{i}] {u}\n")
        saved_files.append(str(txt_path))
        logger.info(f"Text report saved to {txt_path}")

    return saved_files

if __name__ == "__main__":
    """
    Continuous loop (same pattern). Scrapes the ONI WTS index page,
    parses the page title and any .pdf links, and saves a small report.
    """
    while True:
        logger.info("Starting web scraper...")

        # ONI WTS index page (pulls from Config if you added ONI_WTS_INDEX_URL there)
        url = getattr(
            Config,
            "ONI_WTS_INDEX_URL",
            "https://www.oni.navy.mil/News/Shipping-Threat-Reports/"
        )

        response = scrape_website(url)

        if response:
            soup = BeautifulSoup(response.content, 'html.parser')
            page_title = soup.title.text.strip() if soup.title else "No title found"

            # collect any absolute/relative PDF links on the page
            pdf_links = []
            for a in soup.find_all("a", href=True):
                href = a["href"]
                if href.lower().endswith(".pdf"):
                    if href.startswith("http"):
                        pdf_links.append(href)
                    else:
                        base = getattr(Config, "ONI_WTS_BASE", "https://www.oni.navy.mil")
                        pdf_links.append(base.rstrip("/") + "/" + href.lstrip("/"))

            scraped_data = {
                'url': url,
                'scraped_at': datetime.now(timezone.utc).isoformat(),
                'title': page_title,
                'pdf_links': pdf_links,
                'found_count': len(pdf_links),
            }

            saved_files = save_scraped_data(scraped_data, base_filename="oni_wts_index")
            logger.info(f"Scraping completed. Files saved: {saved_files}")

        else:
            logger.error("Scraping failed completely")

        logger.info(f"Waiting {Config.SCRAPE_INTERVAL_SECONDS} seconds before next scrape...")
        time.sleep(Config.SCRAPE_INTERVAL_SECONDS)
