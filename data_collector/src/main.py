from .core.metoc import Scraper_jtwc
from .core.meteo import Meteo_api_wrapper
from .core.aviation_weather import Weather_data
from .core.oni.oni_wts_scraper import Scraper_ONI_WTS


def main():
    # Quick test of a single scraper
    #scrapers = [Scraper_jtwc(), Weather_data()]
    #
    #for scraper in scrapers:
    #    scraper.scrape()
    scraper=Meteo_api_wrapper()
    scraper.scrape()


if __name__ == "__main__":
    main()
