#!/usr/bin/env python
import sys
import os
import time
from rmq_client import Rmq_Receiver


def handle_scraped_data(message):
    """Handle data.scraped messages from webscraper"""
    print(f"\n [x] Received Scraped Data:")
    print(f"     Date entries: {len(message.get('date', []))}")
    print(f"     Temperature range: {message.get('temperature_2m', [])[0:3]}")
    print(f"     Source: {message.get('source', 'unknown')}")


def handle_hash_update(message):
    """Handle hash.updated messages from webscraper"""
    print(f"\n [x] Received Hash Update:")
    for url, hash_val in message.items():
        print(f"     {url}: {hash_val[:16]}...")


def main():
    rmq_host = os.getenv('RMQ_HOST', 'rabbitmq')
    exchange_name = "events"
    
<<<<<<< HEAD
    # Define queue bindings - what messages we want to receive
    queue_bindings = {
        "data_processor_scraped": "data.scraped",    # Scraped weather data
        "data_processor_hashes": "hash.updated"      # Hash updates
    }
    
    # Map routing key prefixes to handlers
    handlers = {
        "data.scraped": handle_scraped_data,
        "hash.updated": handle_hash_update
    }
    
    print(f"Connecting to {rmq_host}...")
    receiver = Rmq_Receiver(rmq_host, exchange_name, queue_bindings, handlers)
    
    print(' [*] Waiting for messages from webscraper...')
    print(' [*] Listening for: data.scraped, hash.updated')
    print(' [*] Press CTRL+C to exit\n')
    
    receiver.consume()
    
    # Keep main thread alive
    while True:
        time.sleep(1)

=======
    channel.queue_declare(queue='new_hashes')
    channel.queue_declare(queue='my_damn_data')
    channel.queue_declare(queue= 'testing')
    channel.queue_declare(queue='website_data')
    channel.queue_declare(queue="UI_JOBS_QUEUE")

    def callback(ch, method, properties, body):
        if method.routing_key == 'new_hashes':
            print(f" [x] Received New Hashes: {body}")
        if method.routing_key == 'my_damn_data':
            print(f" [x] Received Website Data: {body}")
        if method.routing_key == 'testing':
            print(f" [x] Received Website Data: {body}")
        if method.routing_key == 'UI_JOBS_QUEUE':
            print(f" [x] Received UI JOBS: {body}")

    channel.basic_consume(queue='new_hashes', on_message_callback=callback, auto_ack=True)
    channel.basic_consume(queue='my_damn_data', on_message_callback=callback, auto_ack=True)
    channel.basic_consume(queue='testing', on_message_callback=callback, auto_ack=True)

    print(' [*] Waiting for messages. To exit press CTRL+C')
    channel.start_consuming()
>>>>>>> beyza_10-26

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\n [!] Interrupted')
        sys.exit(0)
