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
    if max_retries is None:
        max_retries = Config.MAX_RETRIES
    headers = {
        'User-Agent': getattr(Config, "USER_AGENT", "Mozilla/5.0")
    }
    for attempt in range(max_retries):
        try:
            delay = random.uniform(Config.DELAY_MIN, Config.DELAY_MAX)
            logger.info(f"[ME-RSS] Waiting {delay:.2f}s before GET {url} ...")
            time.sleep(delay)
            resp = requests.get(url, headers=headers, timeout=Config.TIMEOUT)
            if resp.status_code == 200:
                logger.info(f"[ME-RSS] OK {url}")
                return resp
            logger.warning(f"[ME-RSS] Attempt {attempt+1}: HTTP {resp.status_code}")
        except requests.exceptions.RequestException as e:
            logger.error(f"[ME-RSS] Attempt {attempt+1} failed: {e}")
    logger.error(f"[ME-RSS] Failed to fetch {url} after {max_retries} attempts")
    return None

def parse_rss(xml_text):
    soup = BeautifulSoup(xml_text, "xml")
    items = soup.find_all("item")
    out = []
    for it in items:
        title = (it.title.text.strip() if it.title else "").strip()
        link = (it.link.text.strip() if it.link else "").strip()
        pub = (it.pubDate.text.strip() if it.pubDate else "").strip()
        desc = (it.description.text.strip() if it.description else "").strip()
        # simple id
        nid = str(abs(hash(f"{title}|{pub}|{link}")) % (10**16))
        out.append({
            "news_id": nid,
            "title": title,
            "link": link,
            "published": pub,
            "summary": desc
        })
    return out

def save_scraped_data(data, base_filename="maritime_exec_piracy"):
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    saved_files = []
    Path(Config.DATA_DIR).mkdir(parents=True, exist_ok=True)

    if Config.OUTPUT_FORMAT in ['json', 'both']:
        json_path = Path(Config.DATA_DIR) / f"{base_filename}_{timestamp}.json"
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2, ensure_ascii=False)
        saved_files.append(str(json_path))
        logger.info(f"[ME-RSS] JSON saved -> {json_path}")

    if Config.OUTPUT_FORMAT in ['text', 'both']:
        txt_path = Path(Config.DATA_DIR) / f"{base_filename}_{timestamp}.txt"
        with open(txt_path, 'w', encoding='utf-8') as f:
            f.write(f"Maritime Executive — Piracy RSS\n{'='*60}\n")
            f.write(f"Scraped at: {data.get('scraped_at','?')} UTC\n")
            f.write(f"Feed: {data.get('feed_url','?')}\n")
            f.write(f"Items: {len(data.get('items', []))}\n\n")
            for i, it in enumerate(data.get('items', [])[:20], start=1):
                f.write(f"[{i}] {it.get('published','?')} | {it.get('title','(no title)')}\n")
                f.write(f"    {it.get('link','')}\n")
        saved_files.append(str(txt_path))
        logger.info(f"[ME-RSS] Text report saved -> {txt_path}")

    return saved_files

if __name__ == "__main__":
    while True:
        feed_url = getattr(
            Config,
            "ME_RSS_URL",
            "https://maritime-executive.com/piracy-news.rss"
        )
        logger.info("[ME-RSS] Starting scrape cycle...")
        resp = scrape_website(feed_url)

        items = parse_rss(resp.text) if resp else []
        payload = {
            "feed_url": feed_url,
            "scraped_at": datetime.now(timezone.utc).isoformat(),
            "items": items
        }
        saved = save_scraped_data(payload, base_filename="maritime_exec_piracy")
        logger.info(f"[ME-RSS] Files saved: {saved}")

        logger.info(f"[ME-RSS] Sleeping {Config.SCRAPE_INTERVAL_SECONDS}s ...")
        time.sleep(Config.SCRAPE_INTERVAL_SECONDS)
