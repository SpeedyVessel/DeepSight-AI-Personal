from ...config import Config
from ...base_scraper import BaseScraper
from playwright.sync_api import sync_playwright
from bs4 import BeautifulSoup
from pathlib import Path
from datetime import datetime, timezone
import re


class Scraper_jtwc(BaseScraper):
    def __init__(self):
        super().__init__("https://www.metoc.navy.mil/jtwc/jtwc.html")
        

    def scrape_website(self):
        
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
                    resp = context.request.get(href)
                    assert resp.ok, f"{href} -> {resp.status()}"
                    raw = resp.body()
                    text = raw.decode("utf-8", errors="replace")
                    print("==================================================================================")
                    print(self.normalize(text))
                    #print(f"========= TW ======== \n {href}")
                    #html = resp.body()
#
                    ##TODO: for now we are saving all hashes, we need to check against hashes stored in db
                    #self.new_hashes[href] = self.hash_scraped_data(html)
                    #print(self.new_hashes[href])
#
                    #soup = BeautifulSoup(html, 'html.parser')
                    #self.save_scraped_data(href, soup.prettify())
                    #print(soup.prettify())
                    
            finally:
                context.close()
                browser.close()

            #self.save_url_hash(self.new_hashes)
            #return soup
    def normalize(self, text: str) -> list[str]:
        # unify newlines and strip trailing whitespace
        t = text.replace("\r\n", "\n").replace("\r", "\n").strip()
        # drop end marker if present
        if t.endswith("NNNN"):
            t = t[: -len("NNNN")].rstrip()
        return t.split("\n")
    
    def parse_content(self, scraped_text):
        
        #https://www.metoc.navy.mil/jtwc/products/wp2425web.txt
        
        return {}
    # these two save functions will eventually turn into RabbitMQ messages to the database   
    def save_scraped_data(self, href, data, base_filename="scraped_data"):
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M")
        beforeTsName = "products/"
        _, _, tsName = href.partition(beforeTsName)
        if tsName.endswith(".txt"):
            tsName = tsName[:-4]
        txt_path = Path(Config.DATA_DIR) / f"{base_filename}_{tsName}_{timestamp}.txt"
        print(txt_path)
        with open(txt_path, 'w', encoding='utf-8') as f:
            f.write(data)
        self.logger.info(f"Text file saved to {txt_path}")

        
    def save_url_hash(self, data, base_filename="hash_data"):
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M")
        txt_path = Path(Config.DATA_DIR) / f"{base_filename}.txt"
        with open(txt_path, 'w', encoding='utf-8') as f:
            for url, hash in data.items():
                f.write(f"url: {url}\nhash: {hash}\n")
            f.write(f"timestamp: {timestamp}")
        self.logger.info(f"Hash data saved to {txt_path}")
    