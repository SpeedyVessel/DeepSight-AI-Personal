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

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(Config.LOG_FILE),
        logging.StreamHandler(),
    ]
)

class SiteScraper:
    def __init__(self, url, max_retries = None, scrape_interval=None):
        self.url = url
        self.max_retries = max_retries
        self.scrape_interval = scrape_interval

        self.logger = logging.getLogger(f"scraper.{self.__class__.__name__}")

    def scrape_website(self, url):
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
        if self.max_retries is None:
            self.max_retries = Config.MAX_RETRIES

        # Set headers to mimic a real browser, helps to avoid bot detection.
        BASE = "https://www.metoc.navy.mil"
        FRAG_URL = f"{BASE}/jtwc/html/tropical.html"

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Referer": f"{BASE}/jtwc/jtwc.html",
        }

        for attempt in range(self.max_retries):
            try:
                # add a delay to scrape attempts to not overload the web server with our scrape attempts
                delay = random.uniform(Config.DELAY_MIN, Config.DELAY_MAX)
                self.logger.info(f"Waiting {delay:.2f} seconds before request...")
                time.sleep(delay)

                with sync_playwright() as p:
                    browser = p.chromium.launch(headless=True)
                    context = browser.new_context(
                    user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36",
                    locale="en-US",
                    timezone_id="America/New_York",
                    viewport={"width": 1366, "height": 768},
                    accept_downloads=True,
                    )       
                    context.set_extra_http_headers({
                        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
                        "Accept-Language": "en-US,en;q=0.9",
                        "Upgrade-Insecure-Requests": "1",
                        "Sec-Fetch-Site": "same-origin",
                        "Sec-Fetch-Mode": "navigate",
                        "Sec-Fetch-User": "?1",
                        "Sec-Fetch-Dest": "document",
                        })
        
                    page = context.new_page()
                    page.goto("https://www.metoc.navy.mil/jtwc/jtwc.html", wait_until="domcontentloaded")
                    page.wait_for_timeout(1500)
                    page.goto("https://www.metoc.navy.mil/jtwc/html?tropical.html", wait_until="domcontentloaded")

                    with page.expect_response("**/jtwc/rss/jtwc.rss*") as rss:
                          page.goto(url, wait_until="domcontentloaded")
                    
                    rss.value.finished()

                    html = page.content()

                    soup = BeautifulSoup(html, 'html.parser')
                    h3 = soup.select_one("h4")
                    content = soup.select_one("#content")
                    #print(soup.prettify())
                    #print(content)


                    page.wait_for_selector("h3:has-text('JTWC Tropical Warnings')")
                    heading = page.locator("h3:has-text('JTWC Tropical Warnings')").inner_text

                    page.wait_for_selector("#content")
                    page.wait_for_function("document.querySelector('#content') && document.querySelector('#content').innerHTML.trim().length > 0", timeout=15000)

                    content_html = page.locator('#content').inner_html()
                    content_text = page.locator('#content').inner_text()

                    txt_links = page.locator("#content a[href$='.txt']")  # CSS ends-with selector
                    count = txt_links.count()
                    hrefs = []
                    for i in range(count):
                        a = txt_links.nth(i)
                        href = a.get_attribute("href")
                        text = a.inner_text().strip()
                        hrefs.append((text, href))
                        print(href)

                    for text, href in hrefs:
                        resp = context.request.get(href)
                        assert resp.ok, f"{href} -> {resp.status()}"
                        print(f"===== {text} :: {href} =====")
                        print(resp.text())

                    browser.close()

                # response from website
                response = requests.get(url, headers=headers, timeout=Config.TIMEOUT)

                # handle successful response or retry
                if response.status_code == 200:
                    self.logger.info(f"Successfully scraped {url}")
                    

                    r = requests.get(FRAG_URL, headers=headers, timeout=20)
                    print("HTTP:", r.status_code)
                    r.raise_for_status()

                    soup = BeautifulSoup(r.text, "html.parser")
                    # print(soup.prettify())

                    with open("tropical_fragment_direct.html", "w", encoding="utf-8") as f:
                        f.write(r.text)
                    return response
                elif response.status_code == 403:
                    with sync_playwright() as p:
                        browser = p.chromium.launch(headless=True)
                        page = browser.new_page()

                        page.goto(self.url)
                        
                        print("Page Title:", page.title())
                        return response
                else:
                    self.logger.warning(f"Attempt {attempt + 1}: Status {response.status_code}")

            except requests.exceptions.RequestException as e:
                self.logger.error(f"Attempt {attempt + 1} failed: {e}")

        self.logger.error(f"Failed to scrape {url} after {self.max_retries} attempts")
        return None

    def parse_content(self, soup):
        raise NotImplementedError(f"Must implement parsing for {self.url}")
    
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
    
    def build_data_dict(self, soup):
        base_data = {
                'url': self.url,
                'scraped_at': datetime.now(timezone.utc).isoformat(),
                'title': soup.title.text.strip() if soup.title else "No title found",
                # TODO: add extraction logic for websites, update save_scraped_data as needed
            }
        site_data = self.parse_content(soup)
        result = {**base_data, **site_data}
        return result

    def scrape(self):
        self.logger.info(f"Scraping {self.url} ...")
        response = self.scrape_website(self.url)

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
            self.logger.error("Scraping failed completely")

