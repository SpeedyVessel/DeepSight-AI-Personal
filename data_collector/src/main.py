from .core.metoc import Scraper_jtwc
from .core.meteo import Meteo_api_wrapper
from .core.aviation_weather import Weather_data
from .rmq_client import Rmq_Receiver
import time, sys

def main():
    # Quick test of a single scraper
    #scrapers = [Scraper_jtwc(), Weather_data()]
    #
    #for scraper in scrapers:
    #    scraper.scrape()
    scraper=Meteo_api_wrapper()
    scraper.scrape()

    receiver = Rmq_Receiver()
    receiver.consume()

    print("All services running. Press CTRL+C to stop.")

    try: 
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n Shutting down")
        sys.exit(0)


if __name__ == "__main__":
    main()
