from src.config import Config
from core.meteo import Meteo_api_wrapper
import pika
import json
import os, sys
import queue
import threading, time

class Rmq_Receiver:
    def __init__(self):
        self.channels = ["location", "site", "old_hashes"]
        self.work_queue = queue.Queue()
        self.start_workers()

    def start_workers(self):
        #TODO: probably should use environment var for number of workers here
        for i in range (3):
            t = threading.Thread(target=self.worker, daemon=False)
            t.start()

    def worker(self):
        while True:
            message = self.work_queue.get()
            try:
                self.process_message(message)
            except Exception as e:
                print(f"Error processsing message: {e}")
            finally:
                self.work_queue.task_done()

    def process_message(self, message):
        site = message.get("site")
        location = message.get("location")
        stored_hashes = message.get("strored_hashes")
        
        #TODO: add other sites as ready
        if site == "meteo":
            api_wrapper = Meteo_api_wrapper(location["lat"], location["lng"], stored_hashes)
            api_wrapper.scrape()
    
    #TODO: add calls to webscraper requested
    def callback(self, ch, method, properties, body):
        message = json.loads(body)
        self.work_queue.put(message)
        print (f"Queued message: {message.get("site")}")
    
    # Setup each worker to watch it's respective channel
    # instead have 1 consumer that spawns a worker when a message is seen
    # play with exchanges and  
    def start_receiving(self, c_name: str):
        connection = pika.BlockingConnection(pika.ConnectionParameters(host=Config.RMQ_HOST))
        channel = connection.channel()
        channel.queue_declare(queue=c_name)

        channel.basic_consume(queue = c_name, on_message_callback=self.callback, auto_ack=True)

        print(f' [*] Channel "{c_name}" waiting for messages')
        channel.start_consuming()
    
    # Start consumer threads - one per RabbitMQ channel
    def consume(self):
        for c in self.channels:
            t = threading.Thread(target=self.start_receiving, args=(c,), daemon=False)
            t.start()
