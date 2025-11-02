import psycopg2
import os
import json
from dotenv import load_dotenv
from datetime import datetime, timezone
import pika
import pandas as pd
import time
import logging, signal, sys

logging.basicConfig(
    level=logging.INFO,
    format='%(name)s - %(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
    ]
)
from rmq_client import Rmq_Publisher, Rmq_Receiver

logger = logging.getLogger("Data_Processor")

# ------------------------------------------------- DB Connection ------------------------------------------------------------ #
def get_db_connection():
    # Establishes and returns a database connection using .env variables.
    load_dotenv()
    return psycopg2.connect(
        dbname=os.getenv("DB_NAME"), user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"), host=os.getenv("DB_HOST"), port=os.getenv("DB_PORT")
    )

# ------------------------------------------------- RMQ Publisher ------------------------------------------------------------ #
# this object will be callable within the rest of your script.
# You call publisher.publish(<routing_key>, dict[str, any])
publisher = None

# Retry connection to RabbitMQ
max_retries = 10
retry_delay = 3
for attempt in range(max_retries):
    try:
        exchange_name = "events"
        rmq_host = os.getenv('RMQ_HOST', 'rmq_broker')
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
    finally:
        if not publisher:
            raise RuntimeError("Failed to initialize RabbitMQ publisher")

# ------------------------------------------------- DB CRUD Helper Methods ------------------------------------------ #
def insert_data_source(cur, url):
    """Insert a new source or get existing one"""
    cur.execute(
        '''INSERT INTO sources (url)
        VALUES (%s)
        ON CONFLICT (url) DO UPDATE SET URL = EXLUDED.URL
        RETURNING source_id
        ''', (url,))
    return cur.fetchone()[0]

def insert_location(cur, grid):
    """Insert a new location or get an existing one"""
    cur.execute(
        '''INSERT INT0 locations (grid)
        VALUES (%s)
        ON CONFLICT (grid)
        DO UPDATE SET grid = EXCLUDED.grid
        RETURNING location_id
        ''', (grid))
    return cur.fetchone()[0]

def insert_or_updated_hash(cur, source_id, location_id, new_hash):
    """Insert or update hash for a source+location combination"""
    cur.execute(
        '''INSERT INTO source_hashes (source_id, location_id, current_hash, last_updated)
        VALUES (%s, %s, %s, NONW())
        ON CONFLICT (source_id, location_id)
        DO UPDATE SET current_hash = EXCLUDED.current_hash, last_updated = NOW()
        RETURNING hash_id
        ''', (source_id, location_id, new_hash))
    return cur.fetchone()[0]

def get_hash_by_url_grid(cur, url, grid):
    """Retrieve existing hash for a source+grid"""
    cur.execute(
        '''SELECT sh.current_hash, sh.hash_id
        FROM source_hashes sh
        JOIN sources s ON sh.source_id = s.source_id
        JOIN locations l on sh.location_id = l.location_id
        where s.url = %s AND l.grid = %s
        ''', (url, grid))
    result = cur.fetchone()
    return result if result else (None, None)
    
def insert_cyclone_data(cur, hash_id, new_data, mgrs_grid):
    try:
        if new_data:
            print("Inserting cyclone data...")
            cur.execute("""
                INSERT INTO cyclone_fix
                (hash_id, system_name, fix_time, mgrs_grid, dvorak_t_number, imagery_source, raw_json_data)
                VALUES (%s, %s, %s, %s, %s, %s, %s); """,
                (
                    hash_id, new_data.get('system'), new_data.get('fix_time'), mgrs_grid,
                    new_data.get('dvorak'), new_data.get('source'), json.dumps(new_data, default=str)
                ))
            print(f"Cyclone data stored for system: {new_data.get('system')}")
        else:
            print("Cyclone data doesn't exist.")
    except Exception as e:
        print(f"Failed to insert cyclone data: {e}")

def insert_weather_data(cur, source_id, location_id, message_data):
    """
    Insert weather readings from array data.
    Each array index represents one hour of weather data.
    """
    try:
        # Get all the arrays
        timestamps = message_data.get("date", [])
        temps = message_data.get("temperature_2m", [])
        apparent_temps = message_data.get("apparent_temperature", [])
        precip_prob = message_data.get("precipitation_probability", [])
        precip = message_data.get("precipitation", [])
        pressure_msl = message_data.get("pressure_msl", [])
        surface_pressure = message_data.get("surface_pressure", [])
        visibility = message_data.get("visibility", [])
        wind_speed_10m = message_data.get("wind_speed_10m", [])
        wind_speed_80m = message_data.get("wind_speed_80m", [])
        wind_speed_120m = message_data.get("wind_speed_120m", [])
        wind_speed_180m = message_data.get("wind_speed_180m", [])
        wind_dir_10m = message_data.get("wind_direction_10m", [])
        wind_dir_80m = message_data.get("wind_direction_80m", [])
        wind_dir_120m = message_data.get("wind_direction_120m", [])
        wind_dir_180m = message_data.get("wind_direction_180m", [])
        wind_gusts_10m = message_data.get("wind_gusts_10m", [])
        
        # Determine number of records (use longest array)
        num_records = max(
            len(timestamps), len(temps), len(precip), 
            len(pressure_msl), len(wind_speed_10m)
        )
        
        if num_records == 0:
            logger.warning("No weather data arrays found in message")
            return
        
        logger.info(f"Inserting {num_records} weather readings")
        
        # Insert each hourly reading
        for i in range(num_records):
            cur.execute("""
                INSERT INTO weather_readings (
                    source_id, location_id, reading_time,
                    temperature_2m, apparent_temperature, precipitation_probability,
                    precipitation, pressure_msl, surface_pressure, visibility,
                    wind_speed_10m, wind_speed_80m, wind_speed_120m, wind_speed_180m,
                    wind_direction_10m, wind_direction_80m, wind_direction_120m, wind_direction_180m,
                    wind_gusts_10m, raw_json_data
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT DO NOTHING
            """, (
                source_id,
                location_id,
                timestamps[i] if i < len(timestamps) else None,
                temps[i] if i < len(temps) else None,
                apparent_temps[i] if i < len(apparent_temps) else None,
                precip_prob[i] if i < len(precip_prob) else None,
                precip[i] if i < len(precip) else None,
                pressure_msl[i] if i < len(pressure_msl) else None,
                surface_pressure[i] if i < len(surface_pressure) else None,
                visibility[i] if i < len(visibility) else None,
                wind_speed_10m[i] if i < len(wind_speed_10m) else None,
                wind_speed_80m[i] if i < len(wind_speed_80m) else None,
                wind_speed_120m[i] if i < len(wind_speed_120m) else None,
                wind_speed_180m[i] if i < len(wind_speed_180m) else None,
                wind_dir_10m[i] if i < len(wind_dir_10m) else None,
                wind_dir_80m[i] if i < len(wind_dir_80m) else None,
                wind_dir_120m[i] if i < len(wind_dir_120m) else None,
                wind_dir_180m[i] if i < len(wind_dir_180m) else None,
                wind_gusts_10m[i] if i < len(wind_gusts_10m) else None,
                json.dumps(message_data)  # Store full message as backup
            ))
        
        logger.info(f"Successfully inserted {num_records} weather readings")
        
    except Exception as e:
        logger.error(f"Failed to insert weather data: {e}")
        import traceback
        traceback.print_exc()
        raise
 
def read_cyclone_data(cur) -> list:
    try:
        # Cyclone data
        cur.execute("""
            SELECT s.source_url, cf.system_name, cf.fix_time, l.mgrs_grid
            FROM cyclone_fix cf
            JOIN sources s ON cf.source_id = s.source_id
            JOIN locations l ON cf.location_id = l.location_id
            ORDER BY cf.created_at;
        """)
        cyclone_data = cur.fetchall()
        logger.info(f'Found {len(cyclone_data)} rows in Cyclone data')
        return cyclone_data
    except Exception as e:
        print(f"Error can't read query {e}")

def read_weather_data(cur) -> list:
    try:
        # Weather data
        cur.execute("""
            SELECT s.source_url, l.mgrs_grid, wr.reading_time, 
                wr.temperature_2m, wr.pressure_msl, wr.wind_speed_10m
            FROM weather_readings wr
            JOIN sources s ON wr.source_id = s.source_id
            JOIN locations l ON wr.location_id = l.location_id
            ORDER BY wr.reading_time DESC;
        """)
        weather_data = cur.fetchall()
        logger.info(f'Found {len(weather_data)} rows in Weather data')
        return weather_data
    except Exception as e:
        print(f"Error can't read query {e}")

def read_wave_data(cur) -> list:
    #TODO implement wave data sql
    pass

def read_piracy_data(cur) -> list:
    #TODO implement piracy data sql
    pass

# ------------------------------------------------- Handlers for RMQ ---------------------------------------- #

def handle_ui_jobs(message_data):
    payload = message_data.get('payload', {})
    grid = payload.get('grid')
    prompt = payload.get('query')
    request_id = message_data.get('request_id')

    if not grid:
        logger.error("Missing required fields: payload.grid")
        return
    
    conn = get_db_connection()
    cur = conn.cursor()

    try:
        cur.execute("SELECT location_id FROM locations WHERE grid = %s", (grid))
        location = cur.fetchone()
    except Exception as e:
        logger.error(f'Database query failed: {e}')
        send_error_response('Database error', request_id)
        return
    finally:
        conn.close()

    if location:
        location_id = location[0]
        logger.info(f"Location found: location_id={location_id}")
        handle_existing_location(grid, prompt, request_id)
    else:
        logger.info(f"No data for grid {grid}, sending to scraper")
        handle_new_location(grid, prompt, request_id)

def handle_existing_location(grid, prompt, request_id):
    conn = get_db_connection()
    cur = conn.cursor()

    try:
        search_results = build_rag_dataset(cur, grid)
    except Exception as e:
        logger.error(f"Search failed: {e}")
        send_error_response('DB Search failed', request_id)
        return
    finally:
        conn.close() 
    #TODO this should check the date of the search results.  only forward current results to rag
    if search_results:
        logger.info(f"Found {len(search_results)} records, sending to RAG")
        publish_rag_request(grid, prompt, request_id, search_results)
    else:
        logger.warning(f"No recent data for {grid}, sending to scraper")
        handle_new_location(grid, prompt, request_id)

def publish_rag_request(grid, prompt, request_id, data):
    """Publish request to RAG system"""
    #TODO maybe build data set for RAG, include it in rag_request
    rag_request = {
        'grid': grid,
        'query': prompt,
        'request_id': request_id,
        'data': data
    }
    
    try:
        publisher.publish("rag.request", rag_request)
    except Exception as e:
        logger.error(f"Failed to publish RAG request: {e}")
        send_error_response('Failed to process request', request_id)

def handle_new_location(grid, prompt, request_id):
    scrape_request = {
        "grid": grid,
        "request_id": request_id
    }
    try:
        publisher.publish("scrape.weather", scrape_request)
        # publisher.publish("scrape.wave", scrape_request)
        #TODO need a way to verify all scrapers have returned for store/check pending UI requests
        store_pending_ui_request(grid, prompt, request_id)
    except Exception as e:
        logger.error(f"Failed to trigger scrapers: {e}")
        send_error_response("Failed to start data collection", request_id)

pending_requests = {}

def store_pending_ui_request(grid, prompt, request_id):
    """Store a pending UI request that's waiting for scraper data"""
    pending_requests[request_id] = {
        'grid': grid,
        'prompt': prompt,
        'timestamp': datetime.now(timezone.utc)
    }
    logger.info(f"Stored pending request {request_id}. Waiting on webscraper...")

def send_error_response(message, request_id):
    """Send error response to UI"""
    if not request_id:
        logger.warning(f"Cannot send error: no request_id. Message: {message}")
        return
    try:
        publisher.publish("ui_response",{
            "status": "error",
            "message": message,
            "request_id": request_id
        })
    except Exception as e:
        logger.error(f"Failed to send error response {e}")

def handle_weather_data_v2(message_data):
    logger.info(f" [x] Receiving weather data")

    try:
        conn = get_db_connection()
        cur = conn.cursor()
        
        url = message_data.get('url', 'unknown_source')
        source_id = insert_data_source(cur, url)

        request_id = message_data.get('request_id')
        
        grid = message_data.get('grid')
        location_id = insert_location(cur, grid)

        insert_weather_data(cur, source_id, location_id, message_data)

        conn.commit()
        logger.info(f"Weather data stored successfully for {url}")

        if request_id:
            check_pending_requests(request_id, grid)
        
    except Exception as e:
        logger.error(f"ERROR while processing weather_data: {e}")
        import traceback
        traceback.print_exc()
        if 'conn' in locals() and conn:
            conn.rollback()
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def check_pending_requests(request_id):
    """Check if any pending UI requests can now be fulfilled"""

    request = pending_requests.get(request_id)
    if request:
        # Search database for the new data
        conn = get_db_connection()
        cur = conn.cursor()
        search_results = build_rag_dataset(cur, grid)
        conn.close()
        
        if search_results:
            # Send to RAG
            grid = request.get("grid")
            prompt = request.get('prompt')
            data = search_results
            
            publish_rag_request(grid, prompt, request_id, data)
            del pending_requests[request_id]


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
        source_id = insert_data_source(cur, url)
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

def handle_wave_data(response):
    #TODO parse and store wave data message
    pass

def handle_store_hash(message_data):
    try:
        logger.info(f" [x] Received hashes from Webscraper: \n Message type: {type(message_data)}")
        
        # Extract required fields
        url = message_data.get('url')
        lat = message_data.get('latitude')
        lon = message_data.get('longitude')
        new_hash = message_data.get('hash')
        
        # Validate
        if not url:
            raise ValueError(f"Missing 'url' in message")
        if lat is None or lon is None:
            raise ValueError(f"Missing latitude/longitude in message")
        if not new_hash:
            raise ValueError(f"Missing 'hash' in message")
        
        logger.info(f"Storing hash for {url} @ ({lat}, {lon}): {new_hash[:8]}...")
        
        conn = get_db_connection()
        cur = conn.cursor()
        
        # Get or create source
        source_id = insert_data_source(cur, url)
        
        # Convert to MGRS and get/create location
        mgrs_grid = latlon_to_mgrs(lat, lon)
        logger.info(f'Scrapers lat/lon converted to: {mgrs_grid}')
        reverse_conversion = mgrs_to_latlon(mgrs_grid)
        logger.info(f'Converting mgrs back to lat/lon: {reverse_conversion}')
        logger.info(f'Original latitude and longitude: \nlat: {lat}\nlon: {lon}')
        logger.info(f'Converted latitude and longitude: \nlat: {reverse_conversion[0]}\nlon: {reverse_conversion[1]}')
        cur.execute("""
            INSERT INTO locations (latitude, longitude, mgrs_grid)
            VALUES (%s, %s, %s)
            ON CONFLICT (latitude, longitude) DO UPDATE 
            SET mgrs_grid = EXCLUDED.mgrs_grid
            RETURNING location_id
        """, (lat, lon, mgrs_grid))
        location_id = cur.fetchone()[0]
        
        # Upsert hash for this source+location
        cur.execute("""
            INSERT INTO source_hashes (source_id, location_id, current_hash, last_updated)
            VALUES (%s, %s, %s, NOW())
            ON CONFLICT (source_id, location_id) DO UPDATE
            SET current_hash = EXCLUDED.current_hash,
                last_updated = NOW()
            RETURNING hash_id
        """, (source_id, location_id, new_hash))
        
        hash_id = cur.fetchone()[0]
        
        conn.commit()
        logger.info(f"Hash stored successfully (hash_id: {hash_id})")
        
        return hash_id
        
    except Exception as e:
        logger.error(f"Failed to store hash: {e}")
        import traceback
        traceback.print_exc()
        if 'conn' in locals() and conn:
            conn.rollback()
        raise
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def handle_get_hash(message_data):
    try:
        logger.info(f" [x] Received hash request from Webscraper: \n Message type: {type(message_data)}")
        conn = get_db_connection()
        cur = conn.cursor()
        
        url = message_data.get('url')
        lat = message_data.get('latitude')
        lon = message_data.get('longitude')
        reply_to = message_data.get('reply_to')
        
        # Look up source and location
        cur.execute("""
            SELECT sh.current_hash, sh.last_updated
            FROM source_hashes sh
            JOIN sources s ON sh.source_id = s.source_id
            JOIN locations l ON sh.location_id = l.location_id
            WHERE s.source_url = %s 
              AND l.latitude = %s 
              AND l.longitude = %s
        """, (url, lat, lon))
        
        result = cur.fetchone()

        if result:
            stored_hash, last_updated = result
            response = {
                'url': url,
                'latitude': lat,
                'longitude': lon,
                'hash': stored_hash,
                'last_updated': last_updated.isoformat(),
                'found': True
            }
            logger.info(f"Hash retrieved: {url} @ ({lat}, {lon}) -> {stored_hash[:8]}...")
        else:
            response = {
                'url': url,
                'latitude': lat,
                'longitude': lon,
                'hash': None,
                'found': False
            }
            logger.info(f"No hash found for: {url} @ ({lat}, {lon})")
        
        # Publish response back to webscraper
        publisher.publish(reply_to, data=response)        
        return response
        
    except Exception as e:
        logger.error(f"Failed to retrieve hash: {e}")
        raise
    finally:
        if conn:
            conn.close()

def handle_rag_response(response):
    response = parse_message_to_dict(response)
    logger.info(f" [x] Received response from LLM: \n Message type: {type(response)}")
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
    
# -------------------------------------------------  SEARCH FUNCTION -------------------------------------------------------- # 

def build_rag_dataset(cur, grid):
    # Searches the database for an MGRS grid based on user input.
    print(f"\n--- Searching for MGRS grid beginning with '{grid}' ---")
    
    # Write a DB query using the MGRS coordinates from the user.
    cur.execute(
        """
        SELECT wr.temperature_2m, wr.apparent_temperature, wr.precipitation_probability, precipitation, wr.pressure_msl, wr.surface_pressure,
        wr.visibility, wr.wind_speed_10m, wr.wind_speed_80m, wr.wind_speed_120m, wr.wind_speed_180m, wr.wind_direction_10m, wr.wind_direction_80m, 
        wr.wind_direction_120m, wr.wind_direction_180m, wr.wind_gusts_10m, l.grid, s.url
        FROM weather_readings wr
        JOIN locations l ON wr.location_id = l.location_id
        JOIN source_hashes sh ON wr.hash_id = sh.hash_id
        JOIN sources ON sh.source_id = s.source_id
        WHERE wr.grid LIKE %s;
        """,
        (grid,)
    )
    results = cur.fetchall() # This variable will hold the "query results".

    #cur.execute(
    #    """
    #    SELECT cf.system_name, cf.mgrs_grid
    #    FROM cyclone_fix cf
    #    WHERE cf.mgrs_grid LIKE %s;
    #    """,
    #    (grid,)
    #)
    #results.extend(cur.fetchall())

    if not results:
        print(f" No records found matching '{grid}'.")
    else:
        print(f" Found {len(results)} matching records:")
        for row in results:
            print(row)
    return results

# ------------------------------------------------- MAIN --------------------------------------------- #

def main():
    # Main function to process the JSON manifest and update the database.
    try:
        conn = get_db_connection()
        cur = conn.cursor()

        # Ensure the database schema is created/updated
        with open('Tables.sql', 'r') as f:
            cur.execute(f.read())
        conn.commit()
        print("Database schema created/updated successfully.")

    except Exception as e:
        print(f"!!! A fatal error occurred: {e}")
    finally:
        if conn:
            conn.close()
            print("Database connection closed.")

    # Dictionaries of routing keys : handlers
    # Routing keys are messages you would like to receive.
    # handlers are any callable code (can be object, method, lambda etc)
    handlers = {
        "user.input": handle_ui_jobs,
        "rag.response": handle_rag_response,
        "newdata.weather": handle_weather_data_v2,
        "newdata.wave": handle_wave_data,
        "hash.store": handle_store_hash,
        "hash.request": handle_get_hash
    }

    # Dictionary of queue name : routing key
    # These are the queues you consume from, along with routing keys
    queue_bindings ={
        "ui_jobs": "user.input",
        "rag_responses": "rag.response",
        "weather_data": "newdata.weather",
        "wave_data": "newdata.wave", 
        "new_hashes": "hash.store",
        "hash_request": "hash.request"
    }

    # This builds your receiver object, and will spawn a thread for each entry in your queue_bindings dictionary
    # Everytime you get a message it will be routed to the appropriate handler in your handlers dictionary
    receiver = Rmq_Receiver(rmq_host, exchange_name, queue_bindings, handlers)
    receiver.consume()

    def shut_down(sig, frame):
        logging.info(f"Shutting down")
        publisher.close()
        sys.exit(0)

    signal.signal(signal.SIGINT, shut_down)   # Ctrl+C
    signal.signal(signal.SIGTERM, shut_down)  # Docker stop

    while True:
        time.sleep(1)

if __name__ == "__main__":
    main()
    # mgrs_coordinates = ""
    # ui_consumer(mgrs_coordinates)
