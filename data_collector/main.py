from config import Config
from src.core import Scraper_jtwc

def main():
    # Quick test of a single scraper
    scraper = Scraper_jtwc()
    result = scraper.scrape()


if __name__ == "__main__":
    main()
