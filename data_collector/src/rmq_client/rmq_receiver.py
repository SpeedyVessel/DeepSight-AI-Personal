import logging, pika, json, threading
from src.config import Config
from src.core.base_scraper import BaseScraper

class Rmq_Receiver:
    def __init__(self, channels: list[str], scrapers: dict[str, BaseScraper]):
        self.scrapers = scrapers
        self.channels = channels
        self.logger = logging.getLogger(f"RMQ_Client")
    
    #TODO: add calls to webscraper requested
    def callback(self, ch, method, properties, body):
        try:
            message = json.loads(body)

            source = message.get("source")
            self.scrapers[source].trigger_now(message)
            self.logger.info(f"Processing {source} data")

            ch.basic_ack(delivery_tag=method.delivery_tag)

        except Exception as e:
            self.logger.error(f"{e}")
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
      
    def start_receiving(self, c_name: str):
        connection = pika.BlockingConnection(pika.ConnectionParameters(host=Config.RMQ_HOST))
        channel = connection.channel()
        channel.queue_declare(queue=c_name, durable=True)
        channel.basic_qos(prefetch_count=20)

        channel.basic_consume(queue = c_name, on_message_callback=self.callback, auto_ack=False)

        self.logger.info(f' [*] Channel "{c_name}" waiting for messages')
        channel.start_consuming()
    
    # listen for messages for each channel
    def consume(self):
        for c in self.channels:
            t = threading.Thread(target=self.start_receiving, args=(c,), daemon=False)
            t.start()
