from .core.metoc import Scraper_jtwc
from .core.aviation_weather import Weather_data

def main():
    # Quick test of a single scraper
    #scrapers = [Scraper_jtwc(), Weather_data()]
    #
    #for scraper in scrapers:
    #    scraper.scrape()
    scraper=Scraper_jtwc()
    scraper.scrape()


if __name__ == "__main__":
    main()
