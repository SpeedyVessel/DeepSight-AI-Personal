from ...config import Config
from ...base_scraper import BaseScraper
import time
import requests

class Scraper_fwcsd(BaseScraper):
    def __init__(self):
        super().__init__("https://www.metoc.navy.mil/fwcsd/fwc-sd.html")
        self.base_url = "https://www.metoc.navy.mil/fwcsd/products/json/"
        self.headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:142.0) Gecko/20100101 Firefox/142.0',
            'Referer': 'https://www.metoc.navy.mil/fwcsd/fwc-sd.html',
            'X-Requested-With': 'XMLHttpRequest'
        }
    
    def parse_content(self, soup):
        url = f"{self.base_url}fwcsd_rp_wrng_data.json"
        params = {
            'format': 'json',
            '_nocache': int(time.time() * 1000)
        }
        
        response = requests.get(url, params=params, headers=self.headers)
        print(f"{response.json()}") if response.status_code == 200 else None
        return {}
    
        #list_elements = soup.select('div.list-block > ul > li')
        #links = []
        #for li in soup.select('div.list-block > ul > li'):
        #    link_element = li.find('a')
        #    print(f"link_element: {link_element}")
        #    print(f"href: {link_element.get('href')}")
        #    if link_element and link_element.get('href'):
        #        links.append(link_element.get('href'))
        #site_data = {
        #    'list_items': [li.get_text(strip=True) for li in list_elements],
        #    'links': links
        #}
        #
        #print(f"{site_data}")
        #return site_data

    def get_warning_data(self):
        url = f"{self.base_url}fwcsd_rp_wrng_data.json"
        params = {
            'format': 'json',
            '_nocache': int(time.time() * 1000)
        }
        
        response = requests.get(url, params=params, headers=self.headers)
        return response.json() if response.status_code == 200 else None
    