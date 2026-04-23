import json, fiona, tempfile
import geopandas as gpd
from typing import Any
from pathlib import Path
from datetime import datetime, timezone
from playwright.sync_api import sync_playwright, Playwright
from ..base_scraper import BaseScraper
from ..mappings.convert_nga_to_schema import convert_nga_to_schema
import hashlib

"""
This scraper collects the publishing date and raw article text from the front page of Maritime Executive Piracy News.

Since many articles lack specific dates/locations, the parser is set up to choose a date/location.
For example, many articles say "happened in late April" or "in early June".
The parser is set up to assign dates of 1, 15, and 28 for 'early', 'mid', and 'late', respectively.
The parser will also estimate a location if specific coordinates are not listed.
You can see this in rag_sqlite_app/jobs/piracy_jobs.py.
"""


class ScraperPiracyMaritimeExec(BaseScraper):
    def __init__(self, publisher):
        super().__init__("https://maritime-executive.com/piracy-news", publisher)
        self.grid = "MARITITME_EXEC_PIRACY_GLOBAL"
    # opens Chromium browser to home url specified by the calling function
    # might change to a different browser later if it works better than Chromium
    def start_browser(self, p, home_url):
        browser = p.chromium.launch()
        context = browser.new_context(accept_downloads=True)
        page = context.new_page()
        page.goto(home_url)
        return browser, context, page

    #hashes entire block of data
    def on_batch_hash(self, items):
        full_json = json.dumps(items, sort_keys=True)
        self.hash_scraped_data(full_json)
        self.publish_updated_hash()
        self.save_hash_data()

    def scrape_website(self) -> list[dict[str, Any]]:
        with sync_playwright() as p:
            browser, context, page = self.start_browser(p, "https://maritime-executive.com/piracy-news")
            # Uncomment line below if connection is slow and no text being returned/scraper not working
            #page.wait_for_selector("div.no-padding h1 a") # wait for links to load

            # collect all links to articles on this page
            links = page.locator("div.no-padding h1 a")
            urls = []
            for i in range(links.count()):
                urls.append(links.nth(i).get_attribute("href"))

            piracy_news_articles = []

            # opens each article in a new tab
            for url in urls:
                article_page = context.new_page()
                article_page.goto(url)

                # Grab date published
                # TODO: verify .image p selector against live site — times out if element is missing
                try:
                    report_date = article_page.locator(".image p").inner_text(timeout=5000)
                except Exception:
                    report_date = ""
                    self.logger.warning(f"Failed to get report date for {url}.")

                # Grab text from paragraphs
                paragraphs = article_page.locator("#article-container p")
                article_text = "\n".join(paragraphs.all_inner_texts())

                raw_article = {
                    "raw_text": article_text,
                    "source_name": url,
                    "report_date": report_date
                }

                # add each article's dict to list of all article dicts
                piracy_news_articles.append(raw_article)

                article_page.close()

        return piracy_news_articles

    def parse_content(self, data: dict) -> None:
        """Processes scraped piracy data: hashes, checks for changes, publishes.
        The raw_text field is what Mistral will later parse into structured fields.
        Keep raw_text intact, adding metadata as needed.
        """

        publish_data = {}
        publish_data['grid'] = ''
        publish_data['url'] = data["source_name"]
        publish_data['source_id'] = self.get_stored_hash()
        publish_data['timestamp'] = datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')
        publish_data['raw_text'] = data['raw_text'] + ' ' + data['report_date'] + '.'

        self.logger.info(
            f"Publishing piracy incident | source: {data['source_name']} | "
            f"Description: {data['raw_text'][:120]}{'...' if len(data['raw_text']) > 120 else ''}"
        )

        # Publish raw piracy data to data_processor
        self.publish_site_data(publish_data)
        self.save_scraped_data(publish_data, "piracy_report")

        return publish_data
