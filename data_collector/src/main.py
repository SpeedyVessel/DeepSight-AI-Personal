from src.config import Config
from .core.metoc import Scraper_jtwc
from .core.meteo import Meteo_api_wrapper
from .core.aviation_weather import Weather_data
from .rmq_client import Rmq_Receiver
import time, sys, logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(Config.LOG_FILE),
        logging.StreamHandler(),
    ]
)

def main():
    channels = ["site", "saved_hashes"]
    scrapers = {
        "meteo": Meteo_api_wrapper()
    }

    for scraper in scrapers.values():
        scraper.start()

    receiver = Rmq_Receiver(channels, scrapers)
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
