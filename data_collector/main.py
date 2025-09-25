from .scrapers.metoc.scraper_fwcsd import Scraper_fwcsd
from .scrapers.metoc.scraper_fwcn import Scraper_fwcn
from .scrapers.metoc.scraper_jtwc import Scraper_jtwc

def main():
    # Quick test of a single scraper
    scraper = Scraper_jtwc()
    result = scraper.scrape()


if __name__ == "__main__":
    main()
