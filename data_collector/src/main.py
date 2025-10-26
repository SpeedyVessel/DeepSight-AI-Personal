import time, sys, logging, signal
from src.config import Config
from .core.metoc import Scraper_jtwc
from .core.meteo import Meteo_api_wrapper
from .core.aviation_weather import Weather_data
from rmq_client import Rmq_Receiver, Rmq_Publisher

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(Config.LOG_FILE),
        logging.StreamHandler(),
    ]
)


def main():
    exchange_name = "events"
    rmq_host = Config.RMQ_HOST
    
    publisher = Rmq_Publisher(rmq_host, exchange_name)

    scrapers = {
        "site.meteo": Meteo_api_wrapper(publisher),
        #"site.oni": Scraper_ONI_WTS(publisher),
    }

    queue_bindings ={
        "meteo_queue": "site.meteo",
        # "oni_queue": "site.oni",
    }
    receiver = Rmq_Receiver(rmq_host, exchange_name, queue_bindings, scrapers)
    receiver.consume()

    for scraper in scrapers.values():
        scraper.start()
    print("All services running. Press CTRL+C to stop.")

    signal.signal(signal.SIGINT, shut_down)   # Ctrl+C
    signal.signal(signal.SIGTERM, shut_down)  # Docker stop

    def shut_down(sig, frame):
         logging.info(f"Shutting down")
         publisher.close()
         sys.exit(0)
    

    while True:
        time.sleep(1)

if __name__ == "__main__":
    main()
