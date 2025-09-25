from ...config import Config
from ...sitescraper import SiteScraper


class Scraper_jtwc(SiteScraper):
    def __init__(self):
        super().__init__("https://www.metoc.navy.mil/jtwc/jtwc.html")

    def parse_content(self, soup):
        #https://www.metoc.navy.mil/jtwc/products/wp2425web.txt
        
        return {}