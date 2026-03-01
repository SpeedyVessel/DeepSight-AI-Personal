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
        self.keep_alive_thread = None
        self._stop_event = threading.Event()
        self.connect()
    
    # Connect to rabbitMQ
    # Do not modify!
    def connect(self):
        try:
            # Establish an AMQP connection to self.host
            self.connection = pika.BlockingConnection(pika.ConnectionParameters(self.host))

            # Set the channel we will publish on
            self.channel = self.connection.channel()

            # Ensure stale keep_alive_threads finish their tasks and end
            if self.keep_alive_thread:
                self.keep_alive_thread.join()

            # unset the _stop_event flag so that our new keep_alive_thread will run
            self._stop_event.clear()

            # Declare an exchange to publish to
            self.channel.exchange_declare(
                exchange=self.exchange_name,
                exchange_type=self.exchange_type,
                durable=True
            )

            # Keep alive daemon will ensure the connection stays open
            self.keep_alive_thread = threading.Thread(target=self.keep_alive, daemon = True)
            self.keep_alive_thread.start()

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
    def publish(self, routing_key: str, data: dict[str, Any], priority:int =0) -> bool:
        '''Publish a message to the RMQ exchange'''
        # Ensure a valid connection exists
        if self.connection is None or self.connection.is_closed:
            self.close()
            self.ensure_connection()

        # The channel this publishes on is a shared resource, this synchronization lock ensures only a single publisher can communicate at a time
        with self.publish_lock:
            try:                
                # Serialize message
                message_body = json.dumps(data)            

                # Publishes a message to self.exchange with the provided routing key and message
                self.channel.basic_publish(
                    exchange=self.exchange_name,
                    routing_key=routing_key,
                    body=message_body,
                    properties=pika.BasicProperties(
                        content_type='application.json',
                        delivery_mode=2,
                        priority=priority
                    )
                )
                self.logger.info(f"Published to '{routing_key}' on exchange '{self.exchange_name}'")
                
            except TypeError as e:
                self.logger.error(f"Failed to serialize message: {e}")
                return False
            except Exception as e:
                self.logger.error(f"Failed to publish: {e}")
                self.close()
                return False    
        return True
    
    def keep_alive(self):
        '''Sends a process_data_event so Rabbit MQ does not close the connection'''
        # Ensure there is a valid connection and stop_event flag is not set
        while self.connection and not self.connection.is_closed and not self._stop_event.is_set():
            try:
                # RabbitMQ will close the connection after 60s of inactivity, this ensures the connection stays open
                self.connection.process_data_events()
                time.sleep(15)
            except Exception as e:
                self.logger.warning(f"keep-alive failed: {e}")
                break

    # Gracefully close the connection
    # Do not modify!
    def close(self):
        '''Gracefully closes the RMQ connection'''
        # set a stop event flag
        self._stop_event.set()
        if self.keep_alive_thread:
            # thread.join() blocks the main thread until the thread join was called on finishes executing
            self.keep_alive_thread.join()
        if self.connection and not self.connection.is_closed:
            # Closes the AMQP connection and resets instance variables to ensure a smooth reconnection
            try:
                self.connection.close()
            except Exception as e:
                self.logger.warning(f"Error closing connection: {e}")
            finally:
                self.connection = None
                self.channel = None
                self.logger.info("Connection closed")
