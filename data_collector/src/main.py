import time, sys, logging, signal
from src.config import Config
from .core.metoc import Scraper_jtwc
from .core.meteo import Meteo_api_weather, Meteo_api_wave
from .core.aviation_weather import Weather_data

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(Config.LOG_FILE),
        logging.StreamHandler(),
    ]
)

from rmq_client import Rmq_Receiver, Rmq_Publisher


def main():
    exchange_name = "events"
    rmq_host = Config.RMQ_HOST

    # this object will be passed into your code.  allowing you to call publisher.publish(<routing_key>, dict[str, any]) 
    # that's it for the publisher!
    publisher = Rmq_Publisher(rmq_host, exchange_name)

    # Dictionaries of routing keys : handlers
    # Routing keys are messages you would like to receive.
    # handlers are any callable code (can be object, method, lambda etc)
    scrapers = {
        "scrape.weather": Meteo_api_weather(publisher),
        "scrape.wave": Meteo_api_wave(publisher),
    
        #"scrape.oni": Scraper_ONI_WTS(publisher),
        #"scrape.noaa": Noaa_api_wrapper(publisher),
    }
    
    # Dictionary of queue name : routing key
    # These are the queues you consume from, along with routing keys
    queue_bindings ={
        "weather_queue": "scrape.weather",
        "wave_queue": "scrape.wave",
        "stored_hashes": "hashes.stored"
        # "oni_queue": "site.oni",
    }
    receiver = Rmq_Receiver(rmq_host, exchange_name, queue_bindings, scrapers)
    receiver.consume()

    for scraper in scrapers.values():
        scraper.start()
    print("All services running. Press CTRL+C to stop.")

    def shut_down(sig, frame):
         logging.info(f"Shutting down")
         publisher.close()
         sys.exit(0)

    signal.signal(signal.SIGINT, shut_down)   # Ctrl+C
    signal.signal(signal.SIGTERM, shut_down)  # Docker stop

    while True:
        time.sleep(1)

if __name__ == "__main__":
    main()
