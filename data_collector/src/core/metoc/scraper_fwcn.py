from src.config import Config
from ..base_scraper import BaseScraper

class Scraper_fwcn(BaseScraper):
    def __init__(self):
        super().__init__("www.metoc.navy.mil/fwcn/products/json/tropical_wrng_data.json?")

    def parse_content(self, soup):
        list_elements = soup.select('div.list-block > ul > li')
        links = []
        for li in soup.select('div.list-block > ul > li'):
            link_element = li.find('a')
            print(f"link_element: {link_element}")
            print(f"href: {link_element.get('href')}")
            if link_element and link_element.get('href'):
                links.append(link_element.get('href'))
        site_data = {
            'list_items': [li.get_text(strip=True) for li in list_elements],
            'links': links
        }
        
        print(f"{site_data}")
        return site_data
    