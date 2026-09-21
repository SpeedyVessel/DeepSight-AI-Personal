import time, sys, logging, signal
from data_collector.src.core.imo.imo_scraper import IMOScraper
from src.config import Config
from .core.metoc import Scraper_jtwc
from .core.meteo import Meteo_api_weather, Meteo_api_wave
from .core.working_piracy_scrapers import ScraperPiracyNGA, ScraperPiracyMaritimeExec

logging.basicConfig(
    level=logging.INFO,
    format='%(name)s - %(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(Config.LOG_FILE),
        logging.StreamHandler(),
    ]
)
# Import this after setting logging.basicConfig so that the loggers inside rmq_client will use our configuration
from rmq_client import Rmq_Receiver, Rmq_Publisher, declare_rag_topology


def main():
    logger = logging.getLogger(f"Data_Collector.{__name__}")
    exchange_name = "events"
    rmq_host = Config.RMQ_HOST

    # this object will be passed into your code.  allowing you to call publisher.publish(<routing_key>, dict[str, any]) 
    # that's it for the publisher!
    weather_publisher = Rmq_Publisher(rmq_host, exchange_name)
    wave_publisher = Rmq_Publisher(rmq_host, exchange_name)
    piracy_publisher = Rmq_Publisher(rmq_host, exchange_name)

    #create the rag.parse queue in case the rag container is slow
    declare_rag_topology(piracy_publisher.channel)

    # Dictionaries of routing keys : handlers
    # Routing keys are messages you would like to receive.
    # handlers are any callable code (can be object, method, lambda etc)
    weather_scraper = Meteo_api_weather(weather_publisher)
    wave_scraper = Meteo_api_wave(wave_publisher)
    nga_piracy_scraper = ScraperPiracyNGA(piracy_publisher)
    maritime_exec_piracy_scraper = ScraperPiracyMaritimeExec(piracy_publisher)
    imo_sraper = IMOScraper(piracy_publisher)
    
    scrapers = {
        "scrape.weather": weather_scraper,
        "scrape.wave": wave_scraper,
        "scrape.imo": imo_sraper,
        #"scrape.oni": Scraper_ONI_WTS(publisher),
    }
    
    # Dictionary of queue name : routing key
    # These are the queues you consume from, along with routing keys
    queue_bindings ={
        "weather_queue": "scrape.weather",
        "hash_response_weather": weather_scraper.response_key,
        "wave_queue": "scrape.wave",
        "hash_response_wave": wave_scraper.response_key,
        "hash_response_piracy": {
            "routing_keys": [
                nga_piracy_scraper.response_key,
                maritime_exec_piracy_scraper.response_key
            ]
        }
        # "oni_queue": "site.oni",
    }

    handlers = scrapers.copy()

    # add class specific handlers to our handler dictionary
    handlers[weather_scraper.response_key] = weather_scraper.handle_hash_response
    handlers[wave_scraper.response_key] = wave_scraper.handle_hash_response
    handlers[nga_piracy_scraper.response_key] = nga_piracy_scraper.handle_hash_response
    handlers[maritime_exec_piracy_scraper.response_key] = maritime_exec_piracy_scraper.handle_hash_response
    receiver = Rmq_Receiver(rmq_host, exchange_name, queue_bindings, handlers)
    receiver.consume()

    # Start webscrapers
    for scraper in scrapers.values():
        scraper.start()
    maritime_exec_piracy_scraper.start()
    nga_piracy_scraper.start()
    logger.info("All services running. Press CTRL+C to stop.")

    def shut_down(sig, frame):
         logger.info(f"Shutting down...")
         weather_publisher.close()
         wave_publisher.close()
         piracy_publisher.close()
         sys.exit(0)

    signal.signal(signal.SIGINT, shut_down)   # Ctrl+C
    signal.signal(signal.SIGTERM, shut_down)  # Docker stop

    while True:
        time.sleep(1)

if __name__ == "__main__":
    main()
