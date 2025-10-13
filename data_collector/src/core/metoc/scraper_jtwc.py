from ..base_scraper import BaseScraper
from src.config import Config
from playwright.sync_api import sync_playwright
from pathlib import Path
from datetime import datetime, timezone
import re
import json


class Scraper_jtwc(BaseScraper):
    def __init__(self):
        super().__init__("https://www.metoc.navy.mil/jtwc/jtwc.html")
        

    def scrape_website(self) -> dict[str, str]:
        # initialize sync_playwright context manager
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            # instantiate our browser context.  hover to see full list of parameters I only needed user agent, ymmv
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
                # wait for the sidebar to load then go to
                with page.expect_response("**/jtwc/rss/jtwc.rss*") as rss:
                      page.goto(self.url, wait_until="domcontentloaded")
                _ = rss.value

                # wait for the headings and content being retrieved to be populated by the sites javascript
                page.wait_for_selector("h3:has-text('JTWC Tropical Warnings')")
                page.wait_for_selector("#content")
                page.wait_for_function("document.querySelector('#content') && document.querySelector('#content').innerHTML.trim().length > 0", timeout=15000)

                # once content is loaded find the links by using a css selector                
                txt_links = page.locator("#content a[href$='fix.txt']")##content a[href$='web.txt'], 
                count = txt_links.count()
                hrefs = []
                
                # add the contents of each div to a list, seperating text from href's
                for i in range(count):
                    a = txt_links.nth(i)
                    href = a.get_attribute("href")
                    text = a.inner_text().strip()
                    hrefs.append((text, href))

                # scrape each href from list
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
                    if self.is_new_hash(href):
                        #pull storm name out of href
                        prefix = "https://www.metoc.navy.mil/jtwc/products/"
                        suffix = "fix.txt"
                        middle = href
                        title = middle.removeprefix(prefix).removesuffix(suffix)

                        # save json with new data
                        self.save_scraped_data(data_dict, title)
                        self.logger.info("Publishing site data to rmq")
                        self.publish_site_data(data_dict)
            finally:
                context.close()
                browser.close()

        self.save_hash_data()
        self.logger.info("Publishing new hash to rmq")
        self.publish_updated_hash()
        return data_dict
    
    def parse_content(self, href, text) -> dict[str, str]:
        
        # pattern that ignores leading and trailing whitespaces selects letters A-G followed by a '.'.
        re_list_marker = re.compile(r"^\s*([A-G])\.\s*(.*)$", re.MULTILINE)

        # Dictionary using Dvorak standard A-G sections as keys, our title as values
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
        # add href and timestamp to dictionary
        fields["href"] = href
        fields["timestamp"] = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

        # add matched groups to fields
        for m in re_list_marker.finditer(text):
            fields[TITLE[m.group(1)]] = m.group(2).strip()
        
        return fields
        

    def normalize(self, text: str) -> list[str]:
        # unify newlines and strip trailing whitespace
        return text.replace("\r\n", "\n").replace("\r", "\n").strip()
    
    