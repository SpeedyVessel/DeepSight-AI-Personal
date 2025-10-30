#!/usr/bin/env python
import sys
import os
import time
from rmq_client import Rmq_Receiver


def handle_weather_data(message):
    """Handle newdata.weather messages from webscraper"""
    print(f"\n [x] Received Scraped Data:")
    print(f"     Date entries: {len(message.get('date', []))}")
    print(f"     Temperature range: {message.get('temperature_2m', [])[0:3]}")
    print(f"     Source: {message.get('source', 'unknown')}")

def handle_wave_data(message):
    """Handle newdata.wave messages from webscraper"""
    print(message)


def handle_hash_update(message):
    """Handle hash.updated messages from webscraper"""
    print(f"\n [x] Received Hash Update:")
    for url, hash_val in message.items():
        print(f"     {url}: {hash_val[:16]}...")

def handle_rag_response(message):
    """Handle rag.response messages from RAG pipeline"""
    print(f"\n [x] Received RAG Response:")
    print(f"     Original Prompt: {message.get('original_prompt', 'N/A')}")
    print(f"     MGRS Filter: {message.get('mgrs_filter', 'None')}")
    print(f"     Retrieved Docs: {message.get('retrieved_count', 0)}")
    print(f"     Answer: {message.get('llm_answer', message.get('error', 'No response'))}")
    print(f"     Timestamp: {message.get('timestamp', 'N/A')}")

def handle_ui_data(message):
    print(f"\n [x] Received UI Request:")
    print(message)
    print("done ui data")

def handle_hash(message):
    print(message)
    print("done handle hash")

def handle_rag_process(message):
    print(f"\n [x] Received UI Request:")
    print(message)
    print("done rag process")
    
def handle_rag_index(message):
    print(message)
    print("done rag index")

def handle_data_scraped(message):
    print(message)
    print("done data scraped")

def handle_static_data(message):
    print(message)
    print("done static data")



def main():
    rmq_host = os.getenv('RMQ_HOST', 'rabbitmq')
    exchange_name = "events"
    
    # Define queue bindings - what messages we want to receive
    queue_bindings = {
        # webscraper publishes
        "scraped_data": "newdata.weather",    
        "scraped_data": "newdata.wave",
        "new_hashes": "hash.updated", 
        
             
        "data_processor_rag": "rag.response",

        # Temperory Test
        "ui_jobs": "user.input",
        "hash_request": "hashes.stored",
        "rag_requests": "rag.process",
        "rag_data": "rag.index",
        "web_data": "data.scraped",
        "grid_sections": "static.data"
    }
    
    # Map routing key prefixes to handlers
    handlers = {
        "newdata.weather": handle_weather_data,
        "newdata.wave": handle_wave_data,
        "hashes.updated": handle_hash_update,
        "rag.response": handle_rag_response,

        "user.input": handle_ui_data,
        "hashes.stored": handle_hash,
        "rag.process": handle_rag_process,
        "rag.index": handle_rag_index,
        "data.scraped": handle_data_scraped,
        "static.data": handle_static_data
    }
    
    print(f"Connecting to {rmq_host}...")
    receiver = Rmq_Receiver(rmq_host, exchange_name, queue_bindings, handlers)
    
    print(' [*] Waiting for messages from webscraper...')
    print(' [*] Listening for: data.scraped, hash.updated, rag.response')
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
