import psycopg2
import os
import json
from dotenv import load_dotenv
from datetime import datetime
import mgrs
import pika
import time

# FOR JOBS from the UI
UI_JOBS_QUEUE = "ui_jobs"
# FOR results going back to the User Interface
UI_RESULTS_QUEUE =  "ui_results"
GRID_SECTIONS_QUEUE = "grid_sections"


def get_db_connection():
    # Establishes and returns a database connection using .env variables.
    load_dotenv()
    return psycopg2.connect(
        dbname=os.getenv("DB_NAME"), user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"), host=os.getenv("DB_HOST"), port=os.getenv("DB_PORT")
    )

def get_or_create_source_id(cur, url):
    # Finds a source by URL or creates it if it doesn't exist.
    cur.execute("SELECT source_id FROM sources WHERE url = %s;", (url,))
    result = cur.fetchone()
    if result:
        return result[0]
    else:
        cur.execute("INSERT INTO sources (url) VALUES (%s) RETURNING source_id;", (url,))
        print(f"  - New URL detected. Created new source record.")
        return cur.fetchone()[0]

def get_latest_hash_for_source(cur, source_id):
    # Retrieves the most recent hash for a given source_id.
    cur.execute(
        "SELECT content_hash FROM source_hashes WHERE source_id = %s ORDER BY scraped_at DESC LIMIT 1;",
        (source_id,)
    )
    result = cur.fetchone()
    return result[0] if result else None

def parse_new_data(data_file_path: str) -> dict | None:
    # Parses a JSON file from the given path into a dictionary.
    try:
        with open(data_file_path, 'r') as f:
            data = json.load(f)
            return data
    except FileNotFoundError:
        print(f"  - ERROR: Data file not found at '{data_file_path}'.")
        return None
    except json.JSONDecodeError:
        print(f"  - ERROR: Could not decode JSON from file '{data_file_path}'.")
        return None
    except Exception as e:
        print(f"  - ERROR: An unexpected error occurred while parsing '{data_file_path}': {e}")
        return None

def store_data(cur, new_data: dict, mgrs_converter):
    # Stores new data from a dictionary into the database.
    try:
        # Extract metadata and payload from the unified dictionary
        metadata = new_data.get('metadata', {})
        source_id = metadata.get('source_id')
        new_hash = metadata.get('new_hash')
        scraped_timestamp_str = metadata.get('scraped_timestamp')
        
        # Insert the new hash and timestamp info into source_hashes
        scraped_at = datetime.strptime(scraped_timestamp_str, '%Y%m%d_%H%M%S')
        cur.execute(
            "INSERT INTO source_hashes (source_id, content_hash, scraped_at) VALUES (%s, %s, %s) RETURNING hash_id;",
            (source_id, new_hash, scraped_at)
        )
        hash_id = cur.fetchone()[0]
        print(f"  - New hash processed. Storing new content.")

        # Parse coordinates and convert to MGRS from the dictionary
        lat_str = new_data.get('latitude', '')
        lon_str = new_data.get('longitude', '')
        mgrs_grid = None
        lat, lon = None, None
        if lat_str and lon_str:
            lat = float(lat_str[:-1]) * (1 if 'N' in lat_str.upper() else -1)
            lon = float(lon_str[:-1]) * (1 if 'E' in lon_str.upper() else -1)
            mgrs_grid = mgrs_converter.toMGRS(lat, lon)

        # Insert the structured data from the dictionary into the cyclone_fixes table
        cur.execute(
            """
            INSERT INTO cyclone_fixes
            (hash_id, system_name, fix_time, latitude, longitude, mgrs_grid, dvorak_t_number, imagery_source, raw_json_data)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);
            """,
            (
                hash_id, new_data.get('system'), new_data.get('fix_time'), lat, lon, mgrs_grid,
                new_data.get('dvorak'), new_data.get('source'), json.dumps(new_data)
            )
        )
        print(f" Successfully stored fix for system: {new_data.get('system')}")

        # Insert the structured data from the dictionary into the weather_reaadings table
        cur.execute(
            """
            INSERT INTO weather_readings
            (hash_id, station_name, latitude, longitude, mgrs_grid, temperature_celsius,
             humidity_percent, wind_speed_kph, wind_direction_degrees, air_pressure_mb, raw_json_data)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
            """,
            (
                hash_id, new_data.get('station'), lat, lon, mgrs_grid, new_data.get('temperature_celsius'), new_data.get('humidity_percent'),
                new_data.get('wind_speed_kph'), new_data.get('wind_direction_degrees'), new_data.get('air_pressure_mb'), json.dumps(new_data)
            )
        )
        print(f" Successfully stored weather data for station: {new_data.get('station')}")

    except Exception as e:
        print(f"  - DATABASE ERROR: Failed to store data: {e}")
        raise e
    
def query_display_data(cur):
    print("Data is in Database")
    try:
        cur.execute(
            """
            SELECT
                s.url,
                cf.system_name,
                cf.fix_time,
                cf.mgrs_grid
            FROM cyclone_fixes cf
            JOIN source_hashes sh ON cf.hash_id = sh.hash_id
            JOIN sources s ON sh.source_id = s.source_id
            ORDER BY sh.scraped_at;
            """)
        results = cur.fetchall()

        if not results:
            print("No Data found in the table")
            return
        print(f"found {len(results)} data in the database ")

    except Exception as e:
        print(f"Error can't read query {e}")

def publish_ui(data_dictionary): #dictionary in ()
        #def publish_my_damn_data(data_dictionary: dict)
        connection = pika.BlockingConnection(pika.ConnectionParameters(host=os.getenv("RMQ_HOST")))
        channel = connection.channel()
        #my_damn_data = "Data...Damn" # json dumps

        #channel.queue_declare(queue='my_damn_data')
        channel.queue_declare(queue='ui_results')
        message_body = data_dictionary
        #message_body = json.dumps(my_damn_data)

        channel.basic_publish(exchange='', routing_key='ui_results', body=message_body, properties=pika.BasicProperties(content_type='application/json'))
        print("Sent ui_results")
        connection.close()

def ui_consumer(mgrs_coordinates):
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
    
    channel.queue_declare(queue='ui_jobs')
    channel.queue_declare(queue='website_data')

    def callback(ch, method, properties, body):
        if method.routing_key == 'ui_jobs':

            #Receive grid coordinates
            print(f" [x] Received ui_jobs: {body.decode()}")
            message_data = json.loads(body.decode('utf-8'))
            mgrs_to_search = message_data['payload']['grid']
            # publish_ui(mgrs_coordinates)

            #Search database
            conn = get_db_connection()
            cur = conn.cursor()
            search_results = search_database(cur, mgrs_to_search)
            conn.close()

            #Publish results
            results_body = json.dumps(search_results)

            #Call the publish_ui with the results
            publish_ui(results_body)
            print(f"Sent {len(search_results)} to front end")

        if method.routing_key == 'website_data':
            print(f" [x] Receiving web_data")
            message_data = json.loads(body.decode('utf-8'))

            try:
                # Extract info from the incoming data
                url = message_data.get('url', 'unknown_source')
                new_hash = message_data.get('new_hash', str(hash(url)))
                scraped_timestamp = message_data.get('scraped_timestamp', datetime.utcnow().strftime('%Y%m%d_%H%M%S'))

                # Connect to database
                conn = get_db_connection()
                cur = conn.cursor()

                # Create/get source
                source_id = get_or_create_source_id(cur, url)
                latest_hash = get_latest_hash_for_source(cur, source_id)

                if latest_hash == new_hash:
                    print("  - Hash unchanged. Skipping insert.")
                    conn.close()
                    return

                # Attach metadata so store_data() can use it
                message_data['metadata'] = {
                    'source_id': source_id,
                    'new_hash': new_hash,
                    'scraped_timestamp': scraped_timestamp
                }

                # Convert coordinates and store into DB
                mgrs_converter = mgrs.MGRS()
                store_data(cur, message_data, mgrs_converter)

                # Commit and close
                conn.commit()
                conn.close()
                print(f"  - Web data stored successfully.\n")

            except Exception as e:
                print(f"  - ERROR while processing website_data: {e}")
                if 'conn' in locals() and conn:
                    conn.rollback()
                    conn.close()

    channel.basic_consume(queue='ui_jobs', on_message_callback=callback, auto_ack=True)
    channel.basic_consume(queue='website_data', on_message_callback=callback, auto_ack=True)

    print(' [*] Waiting for messages. To exit press CTRL+C')
    channel.start_consuming()


def search_database(cur, user_input):
    # Searches the database for an MGRS grid based on user input.
    print(f"\n--- Searching for MGRS grid beginning with '{user_input}' ---")
    # The user's input is the MGRS location to search for.
    search_pattern = f"{user_input}%"
    
    # Write a DB query using the MGRS coordinates from the user.
    cur.execute(
        """
        SELECT cf.system_name, cf.mgrs_grid, cf.latitude::float, cf.longitude::float
        FROM cyclone_fixes cf
        WHERE cf.mgrs_grid LIKE %s;
        """,
        (search_pattern,)
    )
    results = cur.fetchall() # This variable will hold the "query results".

    cur.execute(
        """
        SELECT 'weather' AS type, wr.station_name, wr.mgrs_grid, wr.latitude::float, wr.longitude::float
        FROM weather_readings wr
        WHERE wr.mgrs_grid LIKE %s;
        """,
        (search_pattern,)
    )
    results.extend(cur.fetchall())

    if not results:
        print(f" No records found matching '{user_input}'.")
    else:
        print(f" Found {len(results)} matching records:")
        for row in results:
            system_name, mgrs_grid, lat, lon = row
            print(f" System: {system_name}")
            print(f" MGRS: {mgrs_grid}")
            print(f" Lat/Lon: {lat}, {lon}\n")
    return results

def main():
    # Main function to process the JSON manifest and update the database.
    manifest_path = 'hash_data.json'
    mgrs_converter = mgrs.MGRS()
    conn = None

    processing_start_time = datetime.now()
    print(f"Data processing started at: {processing_start_time}")

    try:
        conn = get_db_connection()
        cur = conn.cursor()

        # Ensure the database schema is created/updated
        with open('Tables.sql', 'r') as f:
            cur.execute(f.read())
        conn.commit()
        print("Database schema created/updated successfully.")

        print(f"\nProcessing manifest file: '{manifest_path}'...")
        with open(manifest_path, 'r') as f:
            hash_data = json.load(f)

        for url, (new_hash, scraped_timestamp) in hash_data.items():
            print(f"\nChecking source: {url}")

            # This dictionary holds the data for the current item in the loop
            message_to_send = {
                "url": url,
                "new_hash": new_hash,
                "scraped_timestamp": scraped_timestamp
            }
            # publish_my_damn_data(message_to_send)
            
            source_id = get_or_create_source_id(cur, url)
            latest_db_hash = get_latest_hash_for_source(cur, source_id)

            if latest_db_hash == new_hash:
                # prints the timestamp even if the hash is unchanged.
                print(f"  - Hash is unchanged. Manifest timestamp is '{scraped_timestamp}'. No action needed.")
            else:
                # This line prints the raw timestamp from the hash manifest.
                print(f" Processing data scraped at: '{scraped_timestamp}'")

                filename_from_url = url.split('/')[-1] # Gets 'wp2725fix.txt'
                identifier = filename_from_url.replace('fix.txt', '') # Gets 'wp2725'
                data_file_path = os.path.join("scraped_data", f"scraped_data_{identifier}.json")
                
                # PARSE the data from the file into a dictionary
                parsed_data = parse_new_data(data_file_path)

                # STORE the data if parsing was successful
                if parsed_data:
                    # Augment the parsed data with the necessary metadata before storing
                    parsed_data['metadata'] = {
                        'source_id': source_id,
                        'new_hash': new_hash,
                        'scraped_timestamp': scraped_timestamp
                    }
                    store_data(cur, parsed_data, mgrs_converter)

        # Commit the entire transaction if all files processed successfully
        conn.commit()
        print("\n--- Data processing complete. ---")

        query_display_data(cur)
        processing_end_time = datetime.now()
        print(f" Data processing finished at: {processing_end_time} ")

    except FileNotFoundError as e:
        print(f"FATAL ERROR: A required file was not found: {e.filename}")
    except Exception as e:
        print(f"!!! A fatal error occurred: {e}")
        if conn:
            # Rollback the transaction if any error occurred during the process
            conn.rollback()
            print("  - Transaction rolled back due to error.")
    finally:
        if conn:
            conn.close()
            print("Database connection closed.")

        

    # mgrs_coordinates = ""
    # ui_consumer(mgrs_coordinates)

if __name__ == "__main__":
    # main()
    mgrs_coordinates = ""
    ui_consumer(mgrs_coordinates)

