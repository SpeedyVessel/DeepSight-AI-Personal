from ...config import Config
from ...base_scraper import BaseScraper
from playwright.sync_api import sync_playwright
from pathlib import Path
from datetime import datetime, timezone
from hashlib import blake2b
import re
import json


class Scraper_jtwc(BaseScraper):
    def __init__(self):
        super().__init__("https://www.metoc.navy.mil/jtwc/jtwc.html")
        

    def scrape_website(self) -> dict[str, str]:
        
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/121.0.0.0 Safari/537.36"
            )       
            context.set_extra_http_headers({
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
                "Accept-Language": "en-US,en;q=0.9",
                "Referer": "https://www.metoc.navy.mil/jtwc/jtwc.html",
                })
    
            page = context.new_page()

            try:
                 
                with page.expect_response("**/jtwc/rss/jtwc.rss*") as rss:
                      page.goto(self.url, wait_until="domcontentloaded")
                _ = rss.value

                page.wait_for_selector("h3:has-text('JTWC Tropical Warnings')")
                page.wait_for_selector("#content")
                page.wait_for_function("document.querySelector('#content') && document.querySelector('#content').innerHTML.trim().length > 0", timeout=15000)                    
                txt_links = page.locator("#content a[href$='fix.txt']")##content a[href$='web.txt'], 
                count = txt_links.count()
                hrefs = []
                

                for i in range(count):
                    a = txt_links.nth(i)
                    href = a.get_attribute("href")
                    text = a.inner_text().strip()
                    hrefs.append((text, href))

                
                for text, href in hrefs:
                    #Get response from website
                    resp = context.request.get(href)
                    assert resp.ok, f"{href} -> {resp.status()}"
                    raw = resp.body()
                    
                    #Convert bytes to text
                    text = self.normalize(raw.decode("utf-8", errors="replace"))
                    #Parse text
                    data_dict = self.parse_content(href, text)
                    
                    #Convert dictionary to json
                    site_json = json.dumps(data_dict, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
                    #Hash new data
                    self.new_hashes[href] = (self.hash_scraped_data(site_json), datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S"))
                    
                    #Check hash against stored hash
                    self.logger.debug(f"Hash exists: {self.is_new_hash}")
                    if self.is_new_hash(href):
                        #pull storm name out of href
                        prefix = "https://www.metoc.navy.mil/jtwc/products/"
                        suffix = "fix.txt"
                        middle = href
                        title = middle.removeprefix(prefix).removesuffix(suffix)

                        self.save_scraped_data(data_dict, title)
                        print(f"New hash: {self.new_hashes[href]}")
            finally:
                context.close()
                browser.close()

        self.save_hash_data()
        return data_dict
    
    def parse_content(self, href, text) -> dict[str, str]:
        
        re_list_marker = re.compile(r"^\s*([A-G])\.\s*(.*)$", re.MULTILINE)

        TITLE = { 
            "A": "system",
            "B": "fix_time",
            "C": "latitude",
            "D": "longitude",
            "E": "source",
            "F": "dvorak",
            "G": "imagery",
        }

        fields = {}
        fields["href"] = href
        fields["timestamp"] = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

        for m in re_list_marker.finditer(text):
            fields[TITLE[m.group(1)]] = m.group(2).strip()
        
        return fields
        
    def hash_scraped_data(self, data) -> str:
        return blake2b(data.encode("utf-8")).hexdigest()

    def normalize(self, text: str) -> list[str]:
        # unify newlines and strip trailing whitespace
        return text.replace("\r\n", "\n").replace("\r", "\n").strip()
        
    
    #This method only for dev purposes, wil remove once functioning.      
    def print_url_hash(self, data, base_filename="hash_data"):
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M")
        txt_path = Path(Config.DATA_DIR) / f"{base_filename}.txt"
        with open(txt_path, 'w', encoding='utf-8') as f:
            for url, hash in data.items():
                f.write(f"url: {url}\nhash: {hash}\n")
            f.write(f"timestamp: {timestamp}")
        self.logger.info(f"Hash data saved to {txt_path}")
    