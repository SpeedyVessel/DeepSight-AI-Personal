import logging, pika, json, threading, pika, time
from typing import Any

class Rmq_Publisher():
    def __init__(self, host, exchange_name: str = None, exchange_type: str = 'topic'):
        self.host = host
        self.exchange_name = exchange_name
        self.exchange_type = exchange_type
        self.logger = logging.getLogger("RMQ_Publisher")
        self.publish_lock = threading.Lock()
        self.connection = None
        self.channel = None
        self.connect()
    
    # Connect to rabbitMQ
    # Do not modify!
    def connect(self):
        try:
            self.connection = pika.BlockingConnection(pika.ConnectionParameters(self.host))
            self.channel = self.connection.channel()

            self.channel.exchange_declare(
                exchange=self.exchange_name,
                exchange_type=self.exchange_type,
                durable=True
            )

            self.logger.info(f"Connected to RabbitMQ, exchange: '{self.exchange_name}'")

        except Exception as e:
            self.logger.error(f"Failed to connect: {e}")
            raise
    
    # Attempt to reconnect if not connected
    # Do not modify!
    def ensure_connection(self):
        if self.connection is None or self.connection.is_closed:
            self.logger.warning("Connection lost, reconnecting...")
            self.connect()
    
    # Publish method to rmq_broker
    # Do not modify!
    def publish(self, routing_key: str, data: dict[str, Any]) -> bool:
        with self.publish_lock:
            try:
                self.ensure_connection()
                time.sleep(.5)
                
                # Serialize message
                message_body = json.dumps(data)            
    
                self.channel.basic_publish(
                    exchange=self.exchange_name,
                    routing_key=routing_key,
                    body=message_body,
                    properties=pika.BasicProperties(
                        content_type='application.json',
                        delivery_mode=2
                    )
                )
                self.logger.info(f"Published to '{routing_key}' on exchange '{self.exchange_name}'")
                
            except TypeError as e:
                self.logger.error(f"Failed to serialize message: {e}")
                return False
            except Exception as e:
                self.logger.error(f"Failed to publish: {e}")
                self.connection=None
                return False    
        return True
    # Gracefully close the connection
    # Do not modify!
    def close(self):
        if self.connection and not self.connection.is_closed:
            self.connection.close()
            self.logger.info("Connection closed")
