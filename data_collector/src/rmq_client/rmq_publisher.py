import logging, pika, json, threading, pika
from src.config import Config
from typing import Any


class Rmq_Publisher():
    def __init__(self, host, channels: list[str] = None):
        self.host = host
        self.channels = channels or []
        self.logger = logging.getLogger("Rmq_Publisher")
        self.connection = None
        self.channel = None
        self.connect()
    
    # Connect to rabbitMQ
    # Do not modify!
    def connect(self):
        try:
            self.connection = pika.BlockingConnection(pika.ConnectionParameters(self.host))
            self.channel = self.connection.channel()
            self.logger.info("Connected to RabbitMQ")
        except Exception as e:
            self.logger.error(f"Failed to connect: {e}")
            raise
    
    # Attempt to reconnect if not connected
    # Do not modify!
    def ensure_connection(self):
        if self.connection is None or self.connection.is_closed:
            self.logger.warning("Connection lost, reconnecting...")
    
    # Publish method to rmq_broker
    # Do not modify!
    def publish(self, c_name: str, data: dict[str, Any]) -> bool:
        try:
            self.ensure_connection()

            if self.channels and c_name not in self.channels:
                self.logger.warning(f"Queue '{c_name}' not in channel list")
                return False
            
            # Serialize message
            message_body = json.dumps(data)

            self.channel.basic_publish(exchange="", routing_key=c_name, body=message_body, properties=pika.BasicProperties(content_type='application.json', delivery_mode=2))
            return True
        except json.JSONEncodeError as e:
            self.logger.error(f"Failed to serialize message: {e}")
            return False
        except Exception as e:
            self.logger.error(f"Failed to publish: {e}")
            self.connection=None
            return False
    
    # Gracefully close the connection
    # Do not modify!
    def close(self):
        if self.connection and not self.connection.is_closed:
            self.connection.close()
            self.logger.infor("Connection closed")
