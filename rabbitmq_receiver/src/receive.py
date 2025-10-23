#!/usr/bin/env python
import pika, sys, os
import time

def main():
    rmq_host = os.getenv('RMQ_HOST', 'rmq_broker')
    max_retries = 10
    retry_delay = 3

    for attempt in range(max_retries):
        try:
            print(f"{attempt + 1}/{max_retries}: Connecting to: {rmq_host}...")
            connection = pika.BlockingConnection(pika.ConnectionParameters(host=rmq_host))
            print("Connected Successfully!")
            break
        except pika.exceptions.AMQPConnectionError as e:
            if attempt < max_retries - 1:
                print(f"Connection failed: {e}. Retrying in {retry_delay}s...")
                time.sleep(retry_delay)
            else:
                print("Max retries reached. Exiting.")
                raise
    channel = connection.channel()
    
<<<<<<< HEAD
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
=======
    channel.queue_declare(queue='hw_q')

    def callback(ch, method, properties, body):
        print("hellow from rk")
        if method.routing_key == 'hw_q':
            print(f" [x] print body: {body}")

    channel.basic_consume(queue='hw_q', on_message_callback=callback, auto_ack=True)
>>>>>>> week_10_15

    print(' [*] Waiting for messages. To exit press CTRL+C')
    channel.start_consuming()

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('Interrupted')
        try:
            sys.exit(0)
        except SystemExit:
            os._exit(0)