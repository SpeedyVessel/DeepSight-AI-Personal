import logging, pika, json, threading, time
from datetime import datetime
from typing import Any

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
    ]
)

class Rmq_Receiver:
    def __init__(self, host, exchange: str, queue_bindings: dict[str, str], handlers: dict[str, Any]):
        self.host = host
        self.exchange = exchange
        self.queue_bindings = queue_bindings
        self.handlers = handlers
        self.logger = logging.getLogger("RMQ_Receiver")
    
    # Code that is called when a message is received.
    # your handlers are classes/methods that will receive the message
    def callback(self, ch, method, properties, body):
        try:
            message = json.loads(body)
            routing_key = method.routing_key

            handler = self.handlers.get(routing_key)

            if handler:
                if hasattr(handler, 'handle_message'):
                    handler.handle_message(message)
                else:
                    handler(message)
            else:
                self.logger.warning(f"No handler for: {routing_key}")
            
            ch.basic_ack(delivery_tag=method.delivery_tag)
            self.logger.info(f"Received message from {routing_key}")

        except Exception as e:
            self.logger.error(f"Callback error: {e}", exc_info=True)            
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)

    # Each thread starts listening to it's respective channel  
    def start_receiving(self, q_name: str, routing_key: str):
        max_retries = 5
        retry_delay = 5

        for attempt in range(max_retries):
            try:
                connection = pika.BlockingConnection(pika.ConnectionParameters(self.host))
                channel = connection.channel()

                channel.exchange_declare(
                    exchange=self.exchange,
                    exchange_type='topic',
                    durable=True
                )

                channel.queue_declare(queue=q_name, durable=True)
                channel.queue_bind(
                    queue=q_name,
                    exchange=self.exchange,
                    routing_key=routing_key
                )

                channel.basic_qos(prefetch_count=20)

                channel.basic_consume(
                    queue=q_name,
                    on_message_callback=self.callback,
                    auto_ack=False
                )
                self.logger.info(f" [*] Listening: '{q_name}' -> '{routing_key}'")
                channel.start_consuming()
                break
            except:
                if attempt < max_retries - 1:
                    print(f"Connection failed, retrying in {retry_delay}s... {attempt+1}")
                    time.sleep(retry_delay)
                else:
                    raise

        
    
    # Start consumer threads, 1 per channel listed in main
    def consume(self):
        for q_name, routing_key in self.queue_bindings.items():
            t = threading.Thread(
                target=self.start_receiving,
                args=(q_name, routing_key),
                daemon=False
            )
            t.start()
