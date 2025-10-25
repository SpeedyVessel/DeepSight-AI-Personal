import time, sys, logging, signal
from src.config import Config
from .core.metoc import Scraper_jtwc
from .core.meteo import Meteo_api_wrapper
from .core.aviation_weather import Weather_data
from .rmq_client import Rmq_Receiver, Rmq_Publisher

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(Config.LOG_FILE),
        logging.StreamHandler(),
    ]
)

def main():
    r_channels = ["site"]
    p_channels = ["website_data", "new_hashes"]
    rmq_host = Config.RMQ_HOST

    publisher = Rmq_Publisher(rmq_host, p_channels)

    def shut_down(sig, frame):
         logging.info(f"Shutting down")
         publisher.close()
         sys.exit(0)
    
    signal.signal(signal.SIGINT, shut_down)   # Ctrl+C
    signal.signal(signal.SIGTERM, shut_down)  # Docker stop
 
    scrapers = {
        "meteo": Meteo_api_wrapper(publisher)
    }

    for scraper in scrapers.values():
        scraper.start()

    receiver = Rmq_Receiver(rmq_host, r_channels, scrapers)
    receiver.consume()
    print("All services running. Press CTRL+C to stop.")

    while True:
        time.sleep(1)

if __name__ == "__main__":
    main()
