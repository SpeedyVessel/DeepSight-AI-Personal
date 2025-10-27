#!/usr/bin/env python
import os
from rmq_client import Rmq_Publisher


def main():
    rmq_host = os.getenv('RMQ_HOST', 'rabbitmq')
    exchange_name = "events"
    
    print(f"Connecting to {rmq_host}...")
    publisher = Rmq_Publisher(rmq_host, exchange_name)
    
    # Send scrape request to webscraper
    scrape_request = {
        'source': 'meteo',
        'location': {
            'lat': '39.7392',
            'lng': '-104.9903'
        },
        'stored_hashes': {}
    }
    
    publisher.publish('scrape.meteo', scrape_request)
    print(" [x] Sent scrape request to webscraper (routing key: scrape.meteo)")
    
    publisher.close()
    print(" [✓] Message sent!")


if __name__ == '__main__':
    main()
