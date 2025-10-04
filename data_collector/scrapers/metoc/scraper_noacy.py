from ...config import Config
from ...base_scraper import BaseScraper

class Scraper_noacy(BaseScraper):
    def __init__(self):
        super().__init__("https://www.metoc.navy.mil/noacy/index.html")

    def parse_content(self, soup):
        return {}