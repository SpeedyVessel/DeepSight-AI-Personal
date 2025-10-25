import logging, pika, json, threading
from src.core.base_scraper import BaseScraper

class Rmq_Receiver:
    # Modify: handler: dict[str, <yourHandlerClass> or any_def_method() if nothing else suits then 'any']
    def __init__(self, host, channels: list[str], handlers: dict[str, BaseScraper]):
        self.host = host
        self.handlers = handlers
        self.channels = channels
        self.logger = logging.getLogger("RMQ_Receiver")
    
    # Code that is called when a message is received.
    # Modify: self.scrapers to self.<your_handlers>
    # Modify: message.get("<label for your message>")
    # your handlers are classes/methods that will receive the message
    def callback(self, ch, method, properties, body):
        try:
            message = json.loads(body)

            #TODO does 'source' handle sites and hashes? does this need to be generalized? What about for other modules?
            # (1) yes, i'll get hashes as part of a scrape request. (2) maybe?
            source = message.get("source")
            self.handlers[source].trigger_now(message)
            self.logger.info(f"Processing {source} data")

            ch.basic_ack(delivery_tag=method.delivery_tag)

        except Exception as e:
            self.logger.error(f"{e}")
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)

    # Each thread starts listening to it's respective channel
    # Do not modify!  
    def start_receiving(self, c_name: str):
        connection = pika.BlockingConnection(pika.ConnectionParameters(self.host))
        channel = connection.channel()
        channel.queue_declare(queue=c_name, durable=True)
        channel.basic_qos(prefetch_count=20)

        channel.basic_consume(queue = c_name, on_message_callback=self.callback, auto_ack=False)

        self.logger.info(f' [*] Channel "{c_name}" waiting for messages')
        channel.start_consuming()
    
    # Start consumer threads, 1 per channel listed in main
    # Do not modify!
    def consume(self):
        for c in self.channels:
            t = threading.Thread(target=self.start_receiving, args=(c,), daemon=False)
            t.start()
