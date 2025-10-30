import psycopg2
import os
import json
from dotenv import load_dotenv
from datetime import datetime
import mgrs
import pika
import pandas as pd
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
        print(f" New URL detected. Created new source record.")
        return cur.fetchone()[0]

def get_latest_hash_for_source(cur, source_id):
    # Retrieves the most recent hash for a given source_id.
    cur.execute("SELECT content_hash FROM source_hashes WHERE source_id = %s ORDER BY scraped_at DESC LIMIT 1;",(source_id,))
    result = cur.fetchone()
    return result[0] if result else None

# ---------------------------------------------------- Parse Method --------------------------------------------------------------- #
def parse_message_to_dict(message) -> dict | None:
    try:
        if isinstance(message, dict):
            print("Parsed: message is already a dictionary")
            return message
        if isinstance(message, bytes):
            message = message.decode('utf-8')
        if isinstance(message, str):
            print("parsing string message into dictionary.....")
            return json.loads(message)
        print("Received unknown message type. Returning empty dictionary")
        return {}
    except json.JSONDecodeError:
        print("Failed to decode Json message")
        return{}
    except Exception as e:
        print(f" Unexpected error while parsing message: {e}")
        return{}
    
# ---------------------------------------------------- DB Store Helper Methods --------------------------------------------------------------- #

def process_mgrs_coordinates(new_data, mgrs_converter):
    # Converts latitude and longitude from "new_data" into MGRS grid coordinates
    lat_str = new_data.get('latitude', '')
    lon_str = new_data.get('longitude', '')
    lat, lon, mgrs_grid = None, None, None

    print("Start MGRS conversion.....")
    print(f"latitude: {lat_str}, Longitude: {lon_str}")

    if lat_str and lon_str:
        try:
            lat = float(lat_str[:-1]) * (1 if 'N' in lat_str.upper() else -1)
            lon = float(lon_str[:-1]) * (1 if 'E' in lon_str.upper() else -1)
            mgrs_grid = mgrs_converter.toMGRS(lat, lon)
            print(f" Successfully converted to MGRS:{mgrs_grid}")
        except Exception as e:
            print(f" Failed to convert MGRS coordinates:{e}")
    else:
        print(" Missing latitude or longitude -> Skipping MGRS conversion")
    return lat, lon, mgrs_grid

def insert_cyclone_data(cur, hash_id, new_data, lat, lon, mgrs_grid):
    try:
        if new_data:
            print("Inserting cyclone data...")
            cur.execute("""
                INSERT INTO cyclone_fix
                (hash_id, system_name, fix_time, latitude, longitude, mgrs_grid, dvorak_t_number, imagery_source, raw_json_data)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s); """,
                (
                    hash_id, new_data.get('system'), new_data.get('fix_time'), lat, lon, mgrs_grid,
                    new_data.get('dvorak'), new_data.get('source'), json.dumps(new_data, default=str)
                ))
            print(f"Cyclone data stored for system: {new_data.get('system')}")
        else:
            print("Cyclone data doesn't exist.")
    except Exception as e:
        print(f"Failed to insert cyclone data: {e}")

def insert_weather_data(cur, hash_id, new_data, lat, lon, mgrs_grid):
    try:
        if new_data:
            print("Inserting weather data...")
            cur.execute("""
                INSERT INTO weather_readings
                (hash_id, latitude, longitude, mgrs_grid, reading_time, temperature_2m, apparent_temperature, precipitation_probability,
                precipitation, pressure_msl, surface_pressure, visibility,wind_speed_10m, wind_direction_10m, wind_gusts_10m, raw_json_data)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);""",
                (
                    hash_id, lat, lon,mgrs_grid, new_data.get("date", [None])[0],  
                    (new_data.get("temperature_2m", [None])[0]), (new_data.get("apparent_temperature", [None])[0]),
                    (new_data.get("precipitation_probability", [None])[0]),(new_data.get("precipitation", [None])[0]),
                    (new_data.get("pressure_msl", [None])[0]), (new_data.get("surface_pressure", [None])[0]),
                    (new_data.get("visibility", [None])[0]), (new_data.get("wind_speed_10m", [None])[0]),
                    (new_data.get("wind_direction_10m", [None])[0]), (new_data.get("wind_gusts_10m", [None])[0]),
                    json.dumps(new_data, default=str)
                ))
            print(f"Weather data stored for grid: {mgrs_grid}")
        else:
            print("Weather data doesn't exist")
    except Exception as e:
        print(f" Failed to insert weather data: {e}")

# --------------------------------------------------------------- Query Helper ------------------------------------------------------------- # 
      
def query_display_data(cur):
    print("Data is in Database")
    try:
        # Cyclone data
        cur.execute("""
            SELECT s.url, cf.system_name, cf.fix_time, cf.mgrs_grid
            FROM cyclone_fix cf
            JOIN source_hashes sh ON cf.hash_id = sh.hash_id
            JOIN sources s ON sh.source_id = s.source_id
            ORDER BY sh.scraped_at;
        """)
        cyclone_results = cur.fetchall()

        # Weather data
        cur.execute("""
            SELECT s.url, wr.mgrs_grid, wr.reading_time, wr.temperature_2m, wr.pressure_msl, wr.wind_speed_10m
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

        #print("\n--- Cyclone Fix Table (first 5 rows) ---")
        #cur.execute("SELECT * FROM cyclone_fix LIMIT 5;")
        #cyclone_df = pd.DataFrame(cur.fetchall(), columns=[desc[0] for desc in cur.description])
        #print(cyclone_df.to_string(index=False))


        #print("\n--- Weather Readings Table (first 5 rows) ---")
        #cur.execute("SELECT * FROM weather_readings LIMIT 5;")
        #weather_df = pd.DataFrame(cur.fetchall(), columns=[desc[0] for desc in cur.description])
        #print(weather_df.to_string(index=False))

    except Exception as e:
        print(f"Error can't read query {e}")

# ---------------------------------------------------- Handlers for RMQ ---------------------------------------- #

def handle_ui_jobs(message_data):
    message_data = parse_message_to_dict(message_data)
    print("Parsed message data:", type(message_data))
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

def handle_weather_data(message_data):
    logger.info(f" [x] Receiving web_data")
    #print(message_data)
    print(type(message_data))
    message_data = parse_message_to_dict(message_data)
    print("Parsed message data:", type(message_data))
    try:
        # Connect to database
        conn = get_db_connection()
        cur = conn.cursor()
        
        url = message_data.get('url', 'unknown_source')
        print(url)
        #new_hash = message_data.get('new_hash', str(hash(url)))
        #print(new_hash)
        raw_hash = message_data.get('new_hash', str(hash(url)))

        # If the hash is a dictionary like {'url': 'hash_value'}, extract the value
        if isinstance(raw_hash, dict):
            new_hash = list(raw_hash.values())[0]  # Take the first (and only) value
        else:
            new_hash = raw_hash
        print(" Final new_hash value:", new_hash)


        scraped_timestamp = message_data.get('scraped_timestamp', datetime.utcnow().strftime('%Y%m%d_%H%M%S'))
        print(scraped_timestamp)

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
        scraped_at = datetime.strptime(scraped_timestamp, '%Y%m%d_%H%M%S')
        print("Inserting into source_hashes ->", type(new_hash), new_hash)
        cur.execute(
            "INSERT INTO source_hashes (source_id, content_hash, scraped_at) VALUES (%s, %s, %s) RETURNING hash_id;",
            (source_id, new_hash, scraped_at)
        )
        hash_id = cur.fetchone()[0]
        # Convert coordinates and store into DB
        mgrs_converter = mgrs.MGRS()
        lat, lon, mgrs_grid = process_mgrs_coordinates(message_data, mgrs_converter)
        insert_cyclone_data(cur, hash_id, message_data, lat, lon, mgrs_grid)
        insert_weather_data(cur, hash_id, message_data, lat, lon, mgrs_grid)
        # Commit and close
        conn.commit()
        print(f" Web data stored successfully.\n")
        # Show current database contents
        query_display_data(cur)
    except Exception as e:
        print(f"  - ERROR while processing weather_data: {e}")
        if 'conn' in locals() and conn:
            conn.rollback()
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def handle_wave_data(resonse):
    #TODO parse and store wave data message
    pass

def handle_new_hashes(response):
    #TODO parse and store new hashes
    pass

def get_stored_hashes():
    stored_hashes = {}
    #TODO retrieve and publish stored hashes
    publisher.publish("hashes.stored", stored_hashes)

def handle_rag_response(response):
    response = parse_message_to_dict(response)
    logger.info(f" [x] Received response from LLM:", type(response))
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
    
# ------------------------------------------------------  SEARCH FUNCTION -------------------------------------------------------- # 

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

# ---------------------------------------------------- MAIN --------------------------------------------- #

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

    except Exception as e:
        print(f"!!! A fatal error occurred: {e}")
    finally:
        if conn:
            conn.close()
            print("Database connection closed.")

    # mgrs_coordinates = ""

        # Dictionaries of routing keys : handlers
    # Routing keys are messages you would like to receive.
    # handlers are any callable code (can be object, method, lambda etc)
    handlers = {
        "user.input": handle_ui_jobs,
        "rag.response": handle_rag_response,
        "newdata.weather": handle_weather_data,
        "newdata.wave": handle_wave_data,
        "hashes.updated": handle_new_hashes,
        "hashes.stored": get_stored_hashes
    }

    # Dictionary of queue name : routing key
    # These are the queues you consume from, along with routing keys
    queue_bindings ={
        "ui_jobs": "user.input",
        "rag_responses": "rag.response",
        "weather_data": "newdata.weather",
        "wave_data": "newdata.wave", 
        "new_hashes": "hashes.updated",
        "hash_request": "hashes.stored"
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

