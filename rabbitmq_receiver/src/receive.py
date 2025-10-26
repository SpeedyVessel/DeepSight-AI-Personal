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


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\n [!] Interrupted')
        sys.exit(0)
