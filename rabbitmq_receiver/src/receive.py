#!/usr/bin/env python
import sys, os, time
from rmq_client import Rmq_Receiver


def handle_weather_data(message):
    """Handle newdata.weather messages from webscraper"""
    print(f"\n [x] Received newdata.weather message from webscraper:")
    print(f"     Source: {message.get('url', 'unknown')}")
    print(f"     Timestamp: {(message.get('timestamp', 'unknown'))}")
    print(f"     Temperature range: {message.get('temperature_2m', [])[0:3]}")

def handle_wave_data(message):
    """Handle newdata.wave messages from webscraper"""
    print(f"\n [x] Received newdata.wave message from webscraper:")
    print(f"     Source: {message.get('url', 'unknown')}")
    print(f"     Timestamp: {(message.get('timestamp', 'unknown'))}")
    print(f"     Wave Height: {message.get('wave_height', 'No Wave Height data')}")

def handle_hash_update(message):
    """Handle hash.updated messages from webscraper"""
    print(f"\n [x] Received Hash Update:")
    for url, hash_val in message.items():
        print(f"     {url}: {hash_val[:16]}...")

def handle_data_scraped(message):
    print(f"\n [x] Received Scraped Data`:")
    print(message)
    print("done data scraped")

def handle_ui_response(message):
    print(f"\n [x] Received UI Response:")
    print(message)

def handle_hash(message):
    print(f"\n [x] Received Stored hashes:")
    print(message)
    print("done handle hash")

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


def handle_rag_process(message):
    print(f"\n [x] Received UI Request:")
    print(message)
    print("done rag process")

def main():
    rmq_host = os.getenv('RMQ_HOST', 'rabbitmq')
    exchange_name = "events"
    
    # Define queue bindings - what messages we want to receive
    queue_bindings = {
        # webscraper publishes
        "rmqr_web_weather": "newdata.weather",    
        "rmqr_web_wave": "newdata.wave",
        "rmqr_new_hashes": "hash.updated",
        "rmqr_web_data": "data.scraped",

        # data_processor publishes
        "rmqr_dp_ui": "ui_response",
        "rmqr_hash_request": "hashes.stored",

        # rag publishes
        "rmqr_data_processor_rag": "rag.response",

        # ui publishes
        "rmqr_ui_jobs": "user.input",
        "rmqr_rag_requests": "rag.process",
    }
    
    # Map routing key prefixes to handlers
    handlers = {
        "newdata.weather": handle_weather_data,
        "newdata.wave": handle_wave_data,
        "hashes.updated": handle_hash_update, 
        "data.scraped": handle_data_scraped,

        "hashes.stored": handle_hash,
        "ui.response": handle_ui_response,
        
        "rag.response": handle_rag_response,

        "user.input": handle_ui_data,
        "rag.process": handle_rag_process,
    }
    
    print(f"Connecting to {rmq_host}...")
    receiver = Rmq_Receiver(rmq_host, exchange_name, queue_bindings, handlers)
    
    print(f' [*] Listening for: {handlers}')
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
