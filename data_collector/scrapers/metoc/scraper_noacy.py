from ...config import Config
from ...sitescraper import SiteScraper

class Scraper_noacy(SiteScraper):
    def __init__(self):
        super().__init__("https://www.metoc.navy.mil/noacy/index.html")

    def parse_content(self, soup):
        return {}