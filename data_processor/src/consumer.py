import psycopg2
import os
import sys
import json
import pika
import time
from dotenv import load_dotenv
from datetime import datetime
import mgrs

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
            return conn
        except psycopg2.OperationalError as e:
            if attempt < max_retries - 1:
                print(f"Database connection failed: {e}. Retrying in {retry_delay}s...")
                time.sleep(retry_delay)
            else:
                print("Max retries reached for database connection. Exiting.")
                raise

def get_or_create_source_id(cur, url):
    cur.execute("SELECT source_id FROM sources WHERE url = %s;", (url,))
    result = cur.fetchone()
    if result:
        return result[0]
    else:
        cur.execute("INSERT INTO sources (url) VALUES (%s) RETURNING source_id;", (url,))
        print(f"  - New URL for '{url}' detected. Created new source record.")
        return cur.fetchone()[0]

def get_latest_hash_for_source(cur, source_id):
    cur.execute("SELECT content_hash FROM source_hashes WHERE source_id = %s ORDER BY scraped_at DESC LIMIT 1;", (source_id,))
    result = cur.fetchone()
    return result[0] if result else None

def get_mgrs_from_latlon(lat, lon, converter):
    if lat is not None and lon is not None:
        try:
            return converter.toMGRS(lat, lon)
        except Exception:
            return None # Handle potential conversion errors
    return None

# --- Parse and Store Functions ---
def parse_message_data(body: bytes) -> dict | None:
    # Parses a JSON file from the given path into a dictionary.
    try:
        return json.loads(body)
    except json.JSONDecodeError:
        print("  - ERROR: Could not decode JSON from message body.")
        return None

def store_data(cur, hash_id, message_data: dict, mgrs_converter):
    # Stores new data from a dictionary into the database.
    data_type = message_data.get('data_type')
    data_payload = message_data.get('data', {})
    sql_statement = None
    sql_params = None

    if data_type == 'storm':
        lat_str = data_payload.get('latitude', '0N')
        lon_str = data_payload.get('longitude', '0E')
        lat = float(lat_str[:-1]) * (1 if 'N' in lat_str.upper() else -1)
        lon = float(lon_str[:-1]) * (1 if 'E' in lon_str.upper() else -1)
        sql_statement = "INSERT INTO storm_reports (hash_id, system_name, fix_time, latitude, longitude, mgrs_grid, air_pressure_mb, raw_json_data) VALUES (%s, %s, %s, %s, %s, %s, %s, %s);"
        sql_params = (hash_id, data_payload.get('system'), data_payload.get('fix_time'), lat, lon, get_mgrs_from_latlon(lat, lon, mgrs_converter), data_payload.get('air_pressure_mb'), json.dumps(data_payload))
        print(f"  - Storing storm report for: {data_payload.get('system')}")
    elif data_type == 'weather':
        lat = data_payload.get('latitude')
        lon = data_payload.get('longitude')
        sql_statement = "INSERT INTO weather_readings (hash_id, latitude, longitude, mgrs_grid, temperature_celsius, wind_speed_kph, wind_direction_degrees, raw_json_data) VALUES (%s, %s, %s, %s, %s, %s, %s, %s);"
        sql_params = (hash_id, lat, lon, get_mgrs_from_latlon(lat, lon, mgrs_converter), data_payload.get('temperature_celsius'), data_payload.get('wind_speed_kph'), data_payload.get('wind_direction_degrees'), json.dumps(data_payload))
        print(f"  - Storing weather reading for location: {lat}, {lon}")
    elif data_type == 'piracy':
        lat = data_payload.get('latitude')
        lon = data_payload.get('longitude')
        sql_statement = "INSERT INTO piracy_incidents (hash_id, incident_time, latitude, longitude, mgrs_grid, vessel_type, incident_description, raw_json_data) VALUES (%s, %s, %s, %s, %s, %s, %s, %s);"
        sql_params = (hash_id, data_payload.get('incident_time'), lat, lon, get_mgrs_from_latlon(lat, lon, mgrs_converter), data_payload.get('vessel_type'), data_payload.get('description'), json.dumps(data_payload))
        print(f"  - Storing piracy incident.")
    if sql_statement and sql_params:
        cur.execute(sql_statement, sql_params)
        return True
    else:
        print(f"  - ERROR: Unknown data_type '{data_type}'. Cannot store data.")
        return False

# RabbitMQ Consumer Main Logic
def main():
    conn = get_db_connection()
    mgrs_converter = mgrs.MGRS()
    
    rmq_host = os.getenv('RMQ_HOST', 'rabbitmq')
    max_retries = 10
    retry_delay = 5
    connection = None
    for attempt in range(max_retries):
        try:
            print(f"Attempt {attempt + 1}/{max_retries}: Connecting to RabbitMQ at '{rmq_host}'...")
            connection = pika.BlockingConnection(pika.ConnectionParameters(host=rmq_host))
            print("RabbitMQ connection successful.")
            break
        except pika.exceptions.AMQPConnectionError as e:
            if attempt < max_retries - 1:
                print(f"Connection failed: {e}. Retrying in {retry_delay}s...")
                time.sleep(retry_delay)
            else:
                print("Max retries reached for RabbitMQ. Exiting.")
                raise

    channel = connection.channel()
    
    queues = ['storm_data_queue', 'weather_data_queue', 'piracy_data_queue', 'llm_summary_queue']
    for queue_name in queues:
        channel.queue_declare(queue=queue_name, durable=True)
        print(f" [*] Declared queue: {queue_name}")

    def callback(ch, method, properties, body):
        print(f"\n[x] Received message from queue: '{method.routing_key}'")
        try:
            # PARSE the message
            message_data = parse_message_data(body)
            if not message_data:
                ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False) # Reject bad message
                return

            with conn.cursor() as cur:
                hash_id = None
                url = message_data.get('href')
                new_hash = message_data.get('hash')

                # CHECK HASH (if data is from a web scraper)
                if url and new_hash:
                    source_id = get_or_create_source_id(cur, url)
                    latest_db_hash = get_latest_hash_for_source(cur, source_id)
                    if latest_db_hash == new_hash:
                        print("  - Hash is unchanged. Data already processed.")
                        ch.basic_ack(delivery_tag=method.delivery_tag)
                        return

                    scraped_timestamp_str = message_data.get('timestamp')
                    scraped_at = datetime.strptime(scraped_timestamp_str, '%Y%m%d_%H%M%S')
                    cur.execute("INSERT INTO source_hashes (source_id, content_hash, scraped_at) VALUES (%s, %s, %s) RETURNING hash_id;", (source_id, new_hash, scraped_at))
                    hash_id = cur.fetchone()[0]

                # STORE the data
                if store_data(cur, hash_id, message_data, mgrs_converter):
                    conn.commit()
                    ch.basic_ack(delivery_tag=method.delivery_tag)
                    print("[x] Done. Message acknowledged.")
                else:
                    conn.rollback()
                    ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
        except Exception as e:
            print(f"!!! FATAL ERROR processing message: {e}")
            conn.rollback()
            ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)

    for queue_name in queues:
        channel.basic_consume(queue=queue_name, on_message_callback=callback)

    print('\n [*] Waiting for messages. To exit press CTRL+C')
    channel.start_consuming()

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\nInterrupted by user.')
        try:
            sys.exit(0)
        except SystemExit:
            os._exit(0)

