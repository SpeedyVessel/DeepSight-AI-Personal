
# 1. CONSUMER MODE (default or 'consume'):
   # - Runs as a long-running service, listening to multiple RabbitMQ queues.
   # - It consumes data from scrapers, receives requests from the UI, sends prompts to the RAG/LLM, and consumes summaries back from the RAG/LLM.

# 2. SENDER MODE ('send'):
   # - Runs once as a test utility to send sample messages to all queues.

import psycopg2
import os
import sys
import json
import pika
import time
from dotenv import load_dotenv
from datetime import datetime
import mgrs

# Database & Helper Functions
def get_db_connection():
    load_dotenv()
    max_retries = 10
    retry_delay = 3
    for attempt in range(max_retries):
        try:
            print(f"Attempting to connect to the database ({attempt + 1}/{max_retries})...")
            conn = psycopg2.connect(
                dbname=os.getenv("DB_NAME"), user=os.getenv("DB_USER"),
                password=os.getenv("DB_PASSWORD"), host=os.getenv("DB_HOST", "postgres"), port=os.getenv("DB_PORT")
            )
            print("Database connection successful.")
            conn.autocommit = True # Important for handling transactions across different message types
            return conn
        except psycopg2.OperationalError as e:
            if attempt < max_retries - 1:
                print(f"Database connection failed: {e}. Retrying in {retry_delay}s...")
                time.sleep(retry_delay)
            else:
                print("Max retries reached for database connection. Exiting.")
                raise

def get_or_create_source_id(cur, url):
    # Finds a source by URL or creates it if it doesn't exist.
    cur.execute("SELECT source_id FROM sources WHERE url = %s;", (url,))
    result = cur.fetchone()
    if result:
        return result[0]
    else:
        cur.execute("INSERT INTO sources (url) VALUES (%s) RETURNING source_id;", (url,))
        print(f"  - New URL for '{url}' detected. Created new source record.")
        return cur.fetchone()[0]

def get_latest_hash_for_source(cur, source_id):
    # Retrieves the most recent hash for a given source_id.
    cur.execute("SELECT content_hash FROM source_hashes WHERE source_id = %s ORDER BY scraped_at DESC LIMIT 1;", (source_id,))
    result = cur.fetchone()
    return result[0] if result else None

def get_mgrs_from_latlon(lat, lon, converter):
    if lat is not None and lon is not None:
        try:
            return converter.toMGRS(lat, lon)
        except Exception:
            return None
    return None

# SENDER (PRODUCER) LOGIC 
def send_message(channel, queue_name, message_body):
    # Helper function to send a persistent message to a specified queue.
    channel.basic_publish(
        exchange='',
        routing_key=queue_name,
        body=json.dumps(message_body),
        properties=pika.BasicProperties(delivery_mode=2) # Make message persistent
    )
    print(f" [x] Sent message to queue '{queue_name}'")

def run_sender_test(rmq_host):
    # Connects to RabbitMQ and sends one of each type of message for testing.
    print(" Running in Sender Mode ")
    connection = pika.BlockingConnection(pika.ConnectionParameters(host=rmq_host))
    channel = connection.channel()

    # Simulate Web Scrapers sending different data types
    print("\n Simulating Web Scrapers ")
    storm_message = {
        "href": "https://www.metoc.navy.mil/jtwc/products/wp2825fix.txt", "hash": f"storm_{int(time.time())}",
        "timestamp": datetime.now().strftime('%Y%m%d_%H%M%S'), "data_type": "storm",
        "data": { "system": "TEST TYPHOON", "latitude": "15.1N", "longitude": "130.5E", "air_pressure_mb": 925 }
    }
    send_message(channel, 'storm_data_queue', storm_message)
    time.sleep(1)

    weather_message = {
        "href": "https://weather.example.com/data/point_xyz.json", "hash": f"weather_{int(time.time())}",
        "timestamp": datetime.now().strftime('%Y%m%d_%H%M%S'), "data_type": "weather",
        "data": { "latitude": 34.05, "longitude": -118.24, "temperature_celsius": 22.5, "wind_speed_kph": 12.0, "wind_direction_degrees": 270 }
    }
    send_message(channel, 'weather_data_queue', weather_message)
    time.sleep(1)

    piracy_message = {
        "href": "https://piracy.example.com/report/456", "hash": f"piracy_{int(time.time())}",
        "timestamp": datetime.now().strftime('%Y%m%d_%H%M%S'), "data_type": "piracy",
        "data": { "latitude": 5.5, "longitude": 45.6, "incident_time": datetime.now().isoformat(), "vessel_type": "Cargo Ship", "description": "Suspicious skiff reported in the area." }
    }
    send_message(channel, 'piracy_data_queue', piracy_message)
    time.sleep(1)

    # Simulate UI sending a request for an LLM summary
    print("\n Simulating UI Request ")
    ui_request = {"grid_coordinate": "17R NM 12345 67890", "user_id": "test_user"}
    send_message(channel, 'ui_request_queue', ui_request)

    # Simulate the RAG/LLM sending a summary back
    print("\n Simulating RAG/LLM Response ")
    llm_summary = {
        "data_type": "llm_summary",
        "data": { "mgrs_grid": "17R NM 12345 67890", "summary_text": "This is a test summary from the LLM for the requested grid." }
    }
    send_message(channel, 'llm_summary_queue', llm_summary)

    connection.close()
    print("\n[+] All test messages sent.")

# CONSUMER LOGIC 
def parse_message_data(body: bytes) -> dict | None:
    # Parses the JSON string from a RabbitMQ message body into a Python dictionary.
    try:
        return json.loads(body)
    except json.JSONDecodeError:
        print(" ERROR: Could not decode JSON from message body.")
        return None

def store_data(cur, hash_id, message_data: dict, mgrs_converter):
    # Acts as a router to save data to the correct table based on 'data_type'.
    data_type = message_data.get('data_type')
    data_payload = message_data.get('data', {})
    
    if data_type == 'storm':
        lat_str = data_payload.get('latitude', '0N')
        lon_str = data_payload.get('longitude', '0E')
        lat = float(lat_str[:-1]) * (1 if 'N' in lat_str.upper() else -1)
        lon = float(lon_str[:-1]) * (1 if 'E' in lon_str.upper() else -1)
        sql = "INSERT INTO storm_reports (hash_id, system_name, latitude, longitude, mgrs_grid, air_pressure_mb) VALUES (%s, %s, %s, %s, %s, %s);"
        params = (hash_id, data_payload.get('system'), lat, lon, get_mgrs_from_latlon(lat, lon, mgrs_converter), data_payload.get('air_pressure_mb'))
        print(f"  - Storing storm report for: {data_payload.get('system')}")
        cur.execute(sql, params)
        return True
   
    # Logic to handle 'weather' data type
    elif data_type == 'weather':
        lat = data_payload.get('latitude')
        lon = data_payload.get('longitude')
        sql = "INSERT INTO weather_readings (hash_id, latitude, longitude, mgrs_grid, temperature_celsius, wind_speed_kph, wind_direction_degrees) VALUES (%s, %s, %s, %s, %s, %s, %s);"
        params = (hash_id, lat, lon, get_mgrs_from_latlon(lat, lon, mgrs_converter), data_payload.get('temperature_celsius'), data_payload.get('wind_speed_kph'), data_payload.get('wind_direction_degrees'))
        print(f"  - Storing weather reading for location: {lat}, {lon}")
        cur.execute(sql, params)
        return True

    # Logic to handle 'piracy' data type
    elif data_type == 'piracy':
        lat = data_payload.get('latitude')
        lon = data_payload.get('longitude')
        sql = "INSERT INTO piracy_incidents (hash_id, incident_time, latitude, longitude, mgrs_grid, vessel_type, incident_description) VALUES (%s, %s, %s, %s, %s, %s, %s);"
        params = (hash_id, data_payload.get('incident_time'), lat, lon, get_mgrs_from_latlon(lat, lon, mgrs_converter), data_payload.get('vessel_type'), data_payload.get('description'))
        print(f"  - Storing piracy incident.")
        cur.execute(sql, params)
        return True

    elif data_type == 'llm_summary':
        sql = "INSERT INTO llm_summaries (mgrs_grid, summary_text) VALUES (%s, %s);"
        params = (data_payload.get('mgrs_grid'), data_payload.get('summary_text'))
        print(f"  - Storing LLM summary for grid: {data_payload.get('mgrs_grid')}")
        cur.execute(sql, params)
        return True
    
    else:
        print(f"ERROR: Unknown data_type '{data_type}'. Cannot store data.")
        return False

def start_consumer(db_conn, rmq_host):
    # Connects to RabbitMQ and starts the consumer listening loop.
    print(" Running in Consumer Mode ")
    mgrs_converter = mgrs.MGRS()
    connection = pika.BlockingConnection(pika.ConnectionParameters(host=rmq_host))
    channel = connection.channel()
    
    # Declare all queues this script will interact with
    queues_to_listen = ['storm_data_queue', 'weather_data_queue', 'piracy_data_queue', 'llm_summary_queue', 'ui_request_queue']
    queues_to_send_to = ['prompt_to_rag_queue']
    for q_name in queues_to_listen + queues_to_send_to:
        channel.queue_declare(queue=q_name, durable=True)
        print(f" [*] Declared queue: {q_name}")

    def callback(ch, method, properties, body):
        queue_name = method.routing_key
        print(f"\n[x] Received message from queue: '{queue_name}'")
        try:
            message_data = parse_message_data(body)
            if not message_data:
                ch.basic_ack(delivery_tag=method.delivery_tag)
                return

            with db_conn.cursor() as cur:
                # Handle Incoming Data from Scrapers or LLM 
                if queue_name in ['storm_data_queue', 'weather_data_queue', 'piracy_data_queue', 'llm_summary_queue']:
                    hash_id = None
                    # If it's from a scraper, it will have a hash
                    if message_data.get('hash'):
                        url = message_data.get('href')
                        new_hash = message_data.get('hash')
                        source_id = get_or_create_source_id(cur, url)
                        latest_db_hash = get_latest_hash_for_source(cur, source_id)
                        if latest_db_hash == new_hash:
                            print("  - Hash is unchanged. Data already processed.")
                            ch.basic_ack(delivery_tag=method.delivery_tag)
                            return
                        scraped_at = datetime.strptime(message_data.get('timestamp'), '%Y%m%d_%H%M%S')
                        cur.execute("INSERT INTO source_hashes (source_id, content_hash, scraped_at) VALUES (%s, %s, %s) RETURNING hash_id;", (source_id, new_hash, scraped_at))
                        hash_id = cur.fetchone()[0]
                    
                    store_data(cur, hash_id, message_data, mgrs_converter)

                # Handle Incoming Request from UI
                elif queue_name == 'ui_request_queue':
                    grid = message_data.get('grid_coordinate')
                    print(f"  - Received request from UI for grid: {grid}")
                    # Turn around and send a message TO the RAG/LLM
                    prompt_message = {'grid_coordinate': grid}
                    send_message(channel, 'prompt_to_rag_queue', prompt_message)
            
            ch.basic_ack(delivery_tag=method.delivery_tag)
            print("[x] Done. Message acknowledged.")
        except Exception as e:
            print(f" ERROR processing message: {e}")
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)

    for queue_name in queues_to_listen:
        channel.basic_consume(queue=queue_name, on_message_callback=callback)

    print('\n [*] Waiting for messages. To exit press CTRL+C')
    channel.start_consuming()

# Main Function
def main():
    rmq_host = os.getenv('RMQ_HOST', 'rmq_broker')
    
    if len(sys.argv) > 1 and sys.argv[1].lower() == 'send':
        run_sender_test(rmq_host)
        return

    db_conn = None
    try:
        db_conn = get_db_connection()
        start_consumer(db_conn, rmq_host)
    except KeyboardInterrupt:
        print('\nInterrupted by user.')
    except Exception as e:
        print(f"Error occurred in main: {e}")
    finally:
        if db_conn:
            db_conn.close()
            print("Database connection closed.")

if __name__ == '__main__':
    main()
