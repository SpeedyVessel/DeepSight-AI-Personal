import logging, pika, json, threading, time
from datetime import datetime
from typing import Any

class Rmq_Receiver:
    '''Receive and route messages from RabbitMQ exchanges to handlers
    host: str
        RabbitMQ host.
    exchange: str
        exchange to consume from
    queue_bindings: dict[str, str]
        mapping of routing keys to queue names
    handlers: dict[str, Any]
        mapping of routing keys to handler callable code'''
    def __init__(self, host, exchange: str, queue_bindings: dict[str, Any], handlers: dict[str, Any]):
        self.host = host
        self.exchange = exchange
        self.queue_bindings = queue_bindings
        self.handlers = handlers
        self.logger = logging.getLogger("RMQ_Receiver")
    
    # Code that is called when a message is received.
    # your handlers are classes/methods that will receive the message
    def callback(self, ch, method, properties, body):
        '''Executes the logic for consuming a message, this method will acknoweldge the message to RMQ and call the handler code you provided in setup'''
        try:
            # RMQ delivers a json string, this loads it into a dictionary, or list of dictionaries
            message = json.loads(body)

            # Get the handler code provided for the routing key of this message
            routing_key = method.routing_key
            handler = self.handlers.get(routing_key)
            self.logger.info(f"Received message from {routing_key}")

            # Call the handler code with the message delivered to this queue as a parameter
            if handler:
                if hasattr(handler, 'handle_message'):
                    handler.handle_message(message)
                else:
                    handler(message)
            else:
                self.logger.warning(f"No handler for: {routing_key}")
            
            # acknowledge receipt of the message
            ch.basic_ack(delivery_tag=method.delivery_tag)
            self.logger.info(f"Processing message from {routing_key}")
            
        except Exception as e:
            self.logger.error(f"Callback error: {e}", exc_info=True)            
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)

    # Each thread starts listening to it's respective channel  
    def start_receiving(self, q_name: str, routing_keys: list[str], prefetch_count: int = 20, max_priority: int = None):
        '''Establishes a pika AMQP connection to the RMQ service for the provided queue and routing key'''

        #It is difficult to control docker startup timeing.  This for loop will try to connect max_retries times every retry_delay seconds
        max_retries = 5
        retry_delay = 5
        
        for attempt in range(max_retries):
            try:
                # Establish the pika connection to self.host
                connection = pika.BlockingConnection(pika.ConnectionParameters(self.host))

                # Declare a channel to ensure it exists before binding to it
                channel = connection.channel()
                channel.exchange_declare(
                    exchange=self.exchange,
                    exchange_type='topic',
                    durable=True
                )

                # Declare a queue and bind it to the channel
                queue_args = {"x-max-priority": max_priority} if max_priority is not None else {}
                channel.queue_declare(queue=q_name, durable=True, arguments=queue_args)
                for rk in routing_keys:
                    channel.queue_bind(
                        queue=q_name,
                        exchange=self.exchange,
                        routing_key=rk
                )

                # prefetch count is the number of unacknowledged messages RMQ will send to this subscriber 
                channel.basic_qos(prefetch_count=prefetch_count)

                # self.callback will execute the acknowledgement of the message and call the method provided by your handlers
                channel.basic_consume(
                    queue=q_name,
                    on_message_callback=self.callback,
                    auto_ack=False
                )
                self.logger.info(f" [*] Listening: '{q_name}' -> '{routing_keys}'")

                # This is a blocking thread, it will remain blocked until a message is consumed
                channel.start_consuming()

                #exit the for loop once a connection is established
                break
            except:
                # update counters and retry connection
                if attempt < max_retries - 1:
                    print(f"Connection to '{q_name}' -> '{routing_keys}' failed, retrying in {retry_delay}s... {attempt+1}")
                    time.sleep(retry_delay)
                else:
                    # raise the exception if unable to connect
                    raise
 
    # Start consumer threads, 1 per channel listed in main
    def consume(self):
        '''Initialize consumer threads listed in self.queue_bindings'''
        # binds each queue name to a routing key and starts the thread that consumes messages from listed queue:routing_key pairs
        for q_name, binding in self.queue_bindings.items():
            if isinstance(binding, str):
                routing_keys = [binding]
                prefetch_count = 20
                max_priority = None
            else:
                routing_keys = binding["routing_keys"]
                prefetch_count = binding.get("prefetch_count",20)
                max_priority = binding.get("max_priority", None)
            t = threading.Thread(target=self.start_receiving,
                                 args=(q_name, routing_keys),
                                 kwargs={"prefetch_count": prefetch_count, "max_priority": max_priority})
            t.start()
