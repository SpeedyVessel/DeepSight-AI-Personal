import psycopg2
import os
import json
from dotenv import load_dotenv
from datetime import datetime
import mgrs
import pika
import time
import logging, signal, sys
from rmq_client import Rmq_Publisher, Rmq_Receiver

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
    ]
)

logger = logging.getLogger()

# ------------------------------------------------ Global Variables ---------------------------------------------------------- #
# FOR JOBS from the UI
UI_JOBS_QUEUE = "ui_jobs"
# FOR results going back to the User Interface
UI_RESULTS_QUEUE =  "ui_results"
GRID_SECTIONS_QUEUE = "grid_sections"

# ------------------------------------------------- DB Connection ------------------------------------------------------------ #
def get_db_connection():
    # Establishes and returns a database connection using .env variables.
    load_dotenv()
    return psycopg2.connect(
        dbname=os.getenv("DB_NAME"), user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"), host=os.getenv("DB_HOST"), port=os.getenv("DB_PORT")
    )

# ------------------------------------------------- RMQ Connection ----------------------------------------------------------- #
#RMQ publisher setup
exchange_name = "events"
rmq_host = os.getenv('RMQ_HOST', 'rmq_broker')

# this object will be callable within the rest of your code.  allowing you to call publisher.publish(<routing_key>, dict[str, any]) 
# that's it for the publisher!
# Retry connection to RabbitMQ
max_retries = 10
retry_delay = 3

publisher = None
for attempt in range(max_retries):
    try:
        logger.info(f"Attempt {attempt + 1}/{max_retries}: Connecting to RabbitMQ at {rmq_host}...")
        publisher = Rmq_Publisher(rmq_host, exchange_name)
        logger.info("Connected to RabbitMQ successfully!")
        break
    except Exception as e:
        if attempt < max_retries - 1:
            logger.warning(f"Connection failed: {e}. Retrying in {retry_delay}s...")
            time.sleep(retry_delay)
        else:
            logger.error("Max retries reached. Could not connect to RabbitMQ.")
            raise

if not publisher:
    raise RuntimeError("Failed to initialize RabbitMQ publisher")

def shut_down(sig, frame):
     logging.info(f"Shutting down")
     publisher.close()
     sys.exit(0)

signal.signal(signal.SIGINT, shut_down)   # Ctrl+C
signal.signal(signal.SIGTERM, shut_down)  # Docker stop

# ------------------------------------------------- DB Helpers --------------------------------------------------------------- # 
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
    print("Initiating try block")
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

        # Insert the structured data from the dictionary into the cyclone_fix table
        cur.execute(
            """
            INSERT INTO cyclone_fix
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
            (hash_id, latitude, longitude, mgrs_grid, reading_time, temperature_2m, apparent_temperature, precipitation_probability,
             precipitation, pressure_msl, surface_pressure, visibility,wind_speed_10m, wind_direction_10m, wind_gusts_10m, raw_json_data)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
            """,
            (
                hash_id, lat, lon,mgrs_grid, new_data.get("date", [None])[0],  
                (new_data.get("temperature_2m", [None])[0]), (new_data.get("apparent_temperature", [None])[0]),
                (new_data.get("precipitation_probability", [None])[0]),(new_data.get("precipitation", [None])[0]),
                (new_data.get("pressure_msl", [None])[0]), (new_data.get("surface_pressure", [None])[0]),
                (new_data.get("visibility", [None])[0]), (new_data.get("wind_speed_10m", [None])[0]),
                (new_data.get("wind_direction_10m", [None])[0]), (new_data.get("wind_gusts_10m", [None])[0]),
                json.dumps(new_data)
            )
        )
        #print ("Test data")
        print(f" Successfully stored weather data: {new_data.get('date')}")

    except Exception as e:
        print(f"  - DATABASE ERROR: Failed to store data: {e}")
        raise e
    
def query_display_data(cur):
    print("Data is in Database")
    try:
        # Cyclone data
        cur.execute("""
            SELECT
                s.url,
                cf.system_name,
                cf.fix_time,
                cf.mgrs_grid
            FROM cyclone_fix cf
            JOIN source_hashes sh ON cf.hash_id = sh.hash_id
            JOIN sources s ON sh.source_id = s.source_id
            ORDER BY sh.scraped_at;
        """)
        cyclone_results = cur.fetchall()

        # Weather data
        cur.execute("""
            SELECT
                s.url,
                wr.mgrs_grid,
                wr.reading_time,
                wr.temperature_2m,
                wr.pressure_msl,
                wr.wind_speed_10m
            FROM weather_readings wr
            JOIN source_hashes sh ON wr.hash_id = sh.hash_id
            JOIN sources s ON sh.source_id = s.source_id
            ORDER BY sh.scraped_at;
        """)
        weather_results = cur.fetchall()

        total = len(cyclone_results) + len(weather_results)
        if total == 0:
            print("No Data found in the table")
            return       
        print(f"found {total} records in the database ")
        print(f"Cyclone fixes: {len(cyclone_results)}")
        print(f" Weather reading: {len(weather_results)}")

    except Exception as e:
        print(f"Error can't read query {e}")

# ------------------------------ UI Producer ------------------------------------ #

#def publish_ui(data_dictionary): #dictionary in ()
#        connection = pika.BlockingConnection(pika.ConnectionParameters(host=os.getenv("RMQ_HOST")))
#        channel = connection.channel()
#
#        channel.queue_declare(queue='ui_results')
#        message_body = data_dictionary
#
#        channel.basic_publish(exchange='', routing_key='ui_results', body=message_body, properties=pika.BasicProperties(content_type='application/json'))
#        print("Sent ui_results")
#        connection.close()
#
## ------------------------------ LLM Producer ------------------------------------ #
#
#def publish_indexing_request(scraped_data: dict, grid_coordinates: str):
#    # Publishes data and grid coordinates to the LLM for processing.
#    try:
#        connection = pika.BlockingConnection(pika.ConnectionParameters(host=os.getenv("RMQ_HOST")))
#        channel = connection.channel()
#        # Declare the queue that LLM will consume from
#        channel.queue_declare(queue='indexing_requests')
#        # Package the grid and scraped data together
#        payload = {
#            "grid": grid_coordinates,
#            "data": scraped_data
#        }
#        message_body = json.dumps(payload)
#        print(message_body)
#        publisher.publish("rag.index", payload)
#        print(f" Sent data and grid '{grid_coordinates}' to LLM for indexing")
#    except Exception as e:
#        print(f"Failed to publish to LLM: {e}")
#
#def ui_consumer(mgrs_coordinates):
#    rmq_host = os.getenv('RMQ_HOST', 'rmq_broker')
#    max_retries = 10
#    retry_delay = 3
#
#    for attempt in range(max_retries):
#        try:
#            print(f"{attempt + 1}/{max_retries}: Connecting to: {rmq_host}...")
#            connection = pika.BlockingConnection(pika.ConnectionParameters(host=rmq_host))
#            print("Connected Successfully!")
#            break
#        except pika.exceptions.AMQPConnectionError as e:
#            if attempt < max_retries - 1:
#                print(f"Connection failed: {e}. Retrying in {retry_delay}s...")
#                time.sleep(retry_delay)
#            else:
#                print("Max retries reached. Exiting.")
#                raise
#    channel = connection.channel()
#    
#    channel.queue_declare(queue='ui_jobs')
#    channel.queue_declare(queue='website_data')
#    channel.queue_declare(queue='rag_responses')
#
#    def callback(ch, method, properties, body):
#
#        # ----------------- UI Consumer ------------------------------------ #
#
#        if method.routing_key == 'ui_jobs':
#
#            #Receive grid coordinates
#            print(f" [x] Received ui_jobs: {body.decode()}")
#            message_data = json.loads(body.decode('utf-8'))
#            mgrs_to_search = message_data['payload']['grid']
#            # publish_ui(mgrs_coordinates)
#
#            #Search database
#            conn = get_db_connection()
#            cur = conn.cursor()
#            search_results = search_database(cur, mgrs_to_search)
#            conn.close()
#
#            #Publish results
#            results_body = json.dumps(search_results)
#
#            results_dict = json.loads(results_body)
#
#            #Call the publish_ui with the results
#            publish_ui(results_body)
#            print(f"Sent {len(search_results)} to front end")
#
#            # -------------- WEB SCRAPER CONSUMER ----------------------------- #
#
#        if method.routing_key == 'website_data':
#            print(f" [x] Receiving web_data")
#            message_data = json.loads(body.decode('utf-8'))
#            print(message_data)
#            print(type(message_data))
#            
#            try:
#                url = message_data.get('url', 'unknown_source')
#                print(url)
#                new_hash = message_data.get('new_hash', str(hash(url)))
#                print(new_hash)
#                scraped_timestamp = message_data.get('scraped_timestamp', datetime.utcnow().strftime('%Y%m%d_%H%M%S'))
#                print(scraped_timestamp)
#
#                # Connect to database
#                conn = get_db_connection()
#                cur = conn.cursor()
#
#                # Create/get source
#                source_id = get_or_create_source_id(cur, url)
#                latest_hash = get_latest_hash_for_source(cur, source_id)
#
#                if latest_hash == new_hash:
#                    print(" Hash unchanged. Skipping insert.")
#                    conn.close()
#                    return
#
#                # Attach metadata so store_data() can use it
#                message_data['metadata'] = {
#                    'source_id': source_id,
#                    'new_hash': new_hash,
#                    'scraped_timestamp': scraped_timestamp
#                }
#
#                # Convert coordinates and store into DB
#                mgrs_converter = mgrs.MGRS()
#                store_data(cur, message_data, mgrs_converter)
#
#                # Commit and close
#                conn.commit()
#                print(f" Web data stored successfully.\n")
#
#            except Exception as e:
#                print(f"  - ERROR while processing website_data: {e}")
#                if 'conn' in locals() and conn:
#                    conn.rollback()
#            finally:
#                if 'conn' in locals() and conn:
#                    conn.close()
#        
#            # --------------------------- RAG RESPONSE CONSUMER --------------------------- #
##
##        if method.routing_key == 'rag_responses':
#            print(f" [x] Received response from LLM: {body.decode()}")
#            try:
#                response = json.loads(body.decode('utf-8'))
#                mgrs_filter = response.get('mgrs_filter', '')
#                user_prompt = response.get('original_prompt', '')
#                llm_answer = response.get('llm_answer', '')
#
#                conn = get_db_connection()
#                cur = conn.cursor()
#
#                # Insert directly into llm_responses table
#                cur.execute("""
#                    INSERT INTO llm_responses (mgrs_filter, user_prompt, llm_answer)
#                    VALUES (%s, %s, %s);
#                """, (mgrs_filter, user_prompt, llm_answer))
#
#                conn.commit()
#                conn.close()
#
#                print(f" Stored LLM response for grid '{mgrs_filter}' in llm_responses table.")
#
#            except json.JSONDecodeError:
#                print(" Failed to decode LLM response.")
#            except Exception as e:
#                print(f"Database insert failed: {e}")
#
#    channel.basic_consume(queue='ui_jobs', on_message_callback=callback, auto_ack=True)
#    channel.basic_consume(queue='website_data', on_message_callback=callback, auto_ack=True)
#    channel.basic_consume(queue='rag_responses', on_message_callback=callback, auto_ack=True)
#
#    print(' [*] Waiting for messages. To exit press CTRL+C')
#    channel.start_consuming()

def handle_ui_jobs(message_data):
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
    publisher.publish("ui_response", results_body)
    print(f"Sent {len(search_results)} to front end")

def handle_website_data(message_data):
    logger.info(f" [x] Receiving web_data")
    print(message_data)
    print(type(message_data))
    
    try:
        url = message_data.get('url', 'unknown_source')
        print(url)
        new_hash = message_data.get('new_hash', str(hash(url)))
        print(new_hash)
        scraped_timestamp = message_data.get('scraped_timestamp', datetime.utcnow().strftime('%Y%m%d_%H%M%S'))
        print(scraped_timestamp)
        # Connect to database
        conn = get_db_connection()
        cur = conn.cursor()
        # Create/get source
        source_id = get_or_create_source_id(cur, url)
        latest_hash = get_latest_hash_for_source(cur, source_id)
        if latest_hash == new_hash:
            print(" Hash unchanged. Skipping insert.")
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
        print(f" Web data stored successfully.\n")
    except Exception as e:
        print(f"  - ERROR while processing website_data: {e}")
        if 'conn' in locals() and conn:
            conn.rollback()
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def handle_rag_response(response):
    logger.info(f" [x] Received response from LLM: {response}")
    try:
        mgrs_filter = response.get('mgrs_filter', '')
        user_prompt = response.get('original_prompt', '')
        llm_answer = response.get('llm_answer', '')
        conn = get_db_connection()
        cur = conn.cursor()
        # Insert directly into llm_responses table
        cur.execute("""
            INSERT INTO llm_responses (mgrs_filter, user_prompt, llm_answer)
            VALUES (%s, %s, %s);
        """, (mgrs_filter, user_prompt, llm_answer))
        conn.commit()
        conn.close()
        print(f" Stored LLM response for grid '{mgrs_filter}' in llm_responses table.")
    except json.JSONDecodeError:
        print(" Failed to decode LLM response.")
    except Exception as e:
        print(f"Database insert failed: {e}")
    
def search_database(cur, user_input):
    # Searches the database for an MGRS grid based on user input.
    print(f"\n--- Searching for MGRS grid beginning with '{user_input}' ---")
    # The user's input is the MGRS location to search for.
    search_pattern = f"{user_input}%"
    
    # Write a DB query using the MGRS coordinates from the user.
    cur.execute(
        """
        SELECT cf.system_name, cf.mgrs_grid, cf.latitude::float, cf.longitude::float
        FROM cyclone_fix cf
        WHERE cf.mgrs_grid LIKE %s;
        """,
        (search_pattern,)
    )
    results = cur.fetchall() # This variable will hold the "query results".

    cur.execute(
        """
        SELECT wr.mgrs_grid, wr.latitude::float, wr.longitude::float, wr.temperature_2m, wr.pressure_msl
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
            print(row)
    return results

def main():
    # Main function to process the JSON manifest and update the database.
    #manifest_path = 'hash_data.json'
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
       
        # Store parsed data
        #store_data(cur, new_data, mgrs_converter)
        #conn.commit()
        #print("stored data into the database")

        #Test data goes here

        query_display_data(cur)
        print ("searched through the database")
        #store_data(cur, mgrs_converter)
        
        #processing_end_time = datetime.now()
        #print(f" Data processing finished at: {processing_end_time} ")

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

    mgrs_coordinates = ""

        # Dictionaries of routing keys : handlers
    # Routing keys are messages you would like to receive.
    # handlers are any callable code (can be object, method, lambda etc)
    handlers = {
        "user.input": handle_ui_jobs,
        "data.scraped": handle_website_data,
        "rag.response": handle_rag_response
    }

    # Dictionary of queue name : routing key
    # These are the queues you consume from, along with routing keys
    queue_bindings ={
        "ui_jobs": "user.input",
        "website_data": "data.scraped", 
        "rag_responses": "rag.response"
    }

    # This builds your receiver object, and will spawn a thread for each entry in your queue_bindings dictionary
    # Everytime you get a message it will be routed to the appropriate handler in your handlers dictionary
    receiver = Rmq_Receiver(rmq_host, exchange_name, queue_bindings, handlers)
    receiver.consume()

    while True:
        time.sleep(1)

if __name__ == "__main__":
    main()
    # mgrs_coordinates = ""
    # ui_consumer(mgrs_coordinates)

