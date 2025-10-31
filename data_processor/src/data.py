import psycopg2
import os
import json
from dotenv import load_dotenv
from datetime import datetime, timezone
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
    cur.execute("SELECT source_id FROM sources WHERE source_url = %s;", (url,))
    result = cur.fetchone()
    if result:
        return result[0]
    else:
        cur.execute("INSERT INTO sources (source_url) VALUES (%s) RETURNING source_id;", (url,))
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
def latlon_to_mgrs(latitude: float, longitude: float, precision: int = 5) -> str:
    """
    Convert latitude/longitude to MGRS grid reference.
    
    Args:
        latitude: Latitude in decimal degrees (-90 to 90)
        longitude: Longitude in decimal degrees (-180 to 180)
        precision: Number of digits for easting/northing (default 5 = 1m precision)
                  5 = 1m, 4 = 10m, 3 = 100m, 2 = 1km, 1 = 10km
    
    Returns:
        MGRS grid reference string (e.g., '18SUJ2348306479')
    
    Example:
        >>> latlon_to_mgrs(40.7128, -74.0060)
        '18TWL8308201412'
    """
    converter = mgrs.MGRS()
    mgrs_string = converter.toMGRS(latitude, longitude, MGRSPrecision=precision)
    return mgrs_string


def mgrs_to_latlon(mgrs_string: str) -> tuple[float, float]:
    """
    Convert MGRS grid reference to latitude/longitude.
    
    Args:
        mgrs_string: MGRS coordinate string (e.g., '18SUJ2348306479')
    
    Returns:
        Tuple of (latitude, longitude) in decimal degrees
    
    Example:
        >>> mgrs_to_latlon('18TWL8308201412')
        (40.71282069749855, -74.00600192862945)
    """
    try:
        # Remove ALL whitespace (including non-breaking spaces, tabs, etc)
        mgrs_clean = ''.join(mgrs_string.split()).upper()
        logger.info(f"MGRS cleaned: '{mgrs_string}' -> '{mgrs_clean}'")
        
        # Validate basic MGRS format (should be alphanumeric)
        if not mgrs_clean.isalnum():
            raise ValueError(f"Invalid MGRS format: contains non-alphanumeric characters")
        
        # MGRS should be at least 5 characters (grid zone + 2-letter grid square)
        if len(mgrs_clean) < 5:
            raise ValueError(f"Invalid MGRS format: too short (minimum 5 characters)")
        
        converter = mgrs.MGRS()
        lat, lon = converter.toLatLon(mgrs_clean.encode())
        
        logger.info(f"Converted {mgrs_clean} to ({lat}, {lon})")
        return lat, lon
        
    except Exception as e:
        logger.error(f"Failed to convert MGRS '{mgrs_string}' to lat/lon: {e}")
        raise ValueError(f"Invalid MGRS coordinate: {mgrs_string}") from e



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


# --------------------------------------------------------------- Query Helper ------------------------------------------------------------- # 
      
def query_display_data(cur):
    print("Data is in Database")
    try:
        # Cyclone data
        cur.execute("""
            SELECT s.source_url, cf.system_name, cf.fix_time, l.mgrs_grid
            FROM cyclone_fix cf
            JOIN sources s ON cf.source_id = s.source_id
            JOIN locations l ON cf.location_id = l.location_id
            ORDER BY cf.created_at;
        """)
        cyclone_results = cur.fetchall()

        # Weather data
        cur.execute("""
            SELECT s.source_url, l.mgrs_grid, wr.reading_time, 
                wr.temperature_2m, wr.pressure_msl, wr.wind_speed_10m
            FROM weather_readings wr
            JOIN sources s ON wr.source_id = s.source_id
            JOIN locations l ON wr.location_id = l.location_id
            ORDER BY wr.reading_time DESC;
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
    logger.info(f"Received UI request for grid: {message_data['payload']['grid']}")
    
    mgrs_grid = message_data['payload']['grid']
    
    # Search database for existing data
    conn = get_db_connection()
    cur = conn.cursor()
    
    # Check if we have data for this grid
    cur.execute("""
        SELECT COUNT(*) FROM locations 
        WHERE mgrs_grid = %s
    """, (mgrs_grid,))
    
    location_exists = cur.fetchone()[0] > 0
    
    if location_exists:
        # We have data - search and return results
        logger.info(f"Data exists for grid {mgrs_grid}, searching database")
        search_results = search_database(cur, mgrs_grid)
        conn.close()
        
        if search_results:
            # Send to RAG for processing
            rag_request = {
                'grid': mgrs_grid,
                'data': search_results,
                'query': message_data['payload'].get('query', 'Summarize weather data'),
                'request_id': message_data.get('request_id')
            }
            publisher.publish("rag.request", rag_request)
            logger.info(f"Sent {len(search_results)} results to RAG")
        else:
            # Location exists but no recent data - trigger scraper
            logger.warning(f"No recent data for grid {mgrs_grid}, triggering scraper")
            trigger_scraper_for_location(mgrs_grid, message_data.get('request_id'))
    else:
        # No data for this location - trigger scraper
        logger.info(f"No data for grid {mgrs_grid}, triggering scraper")
        conn.close()
        trigger_scraper_for_location(mgrs_grid, message_data.get('request_id'))


def trigger_scraper_for_location(mgrs_grid, request_id=None):
    """Trigger weather and wave scrapers for a new location"""
    try:
        # Convert MGRS - this raises ValueError on failure
        lat, lon = mgrs_to_latlon(mgrs_grid)
        
        scrape_request = {
            'location': {'lat': lat, 'lng': lon},
            'mgrs_grid': mgrs_grid,
            'request_id': request_id,
        }
        
        publisher.publish("scrape.weather", scrape_request)
        publisher.publish("scrape.wave", scrape_request)
        store_pending_ui_request(request_id, mgrs_grid)
        
        publisher.publish("ui_response", {
            'status': 'scraping',
            'message': f'Collecting data for {mgrs_grid}...',
            'request_id': request_id
        })
        
    except ValueError as e:
        # Invalid MGRS format
        logger.error(f"Invalid MGRS: {e}")
        publisher.publish("ui_response", {
            'status': 'error',
            'message': str(e),
            'request_id': request_id
        })
    except Exception as e:
        # Other failures
        logger.error(f"Scraper trigger failed: {e}")
        publisher.publish("ui_response", {
            'status': 'error',
            'message': 'Failed to process request',
            'request_id': request_id
        })


pending_requests = {}  # {request_id: {'grid': mgrs, 'timestamp': datetime}}

def store_pending_ui_request(request_id, mgrs_grid):
    """Store a pending UI request that's waiting for scraper data"""
    pending_requests[request_id] = {
        'grid': mgrs_grid,
        'timestamp': datetime.now(timezone.utc)
    }
    logger.info(f"Stored pending request {request_id} for grid {mgrs_grid}")

def mgrs_to_latlon(mgrs_grid, precision=5):
    """Convert MGRS to lat/lon"""
    import mgrs
    converter = mgrs.MGRS()
    lat, lon = converter.toLatLon(mgrs_grid.encode('utf-8'))
    return round(lat, 3), round(lon, 3)


def handle_weather_data_v2(message_data):
    logger.info(f" [x] Receiving weather data")

    try:
        conn = get_db_connection()
        cur = conn.cursor()
        
        url = message_data.get('url', 'unknown_source')
        lat = message_data.get('latitude')
        lon = message_data.get('longitude')
        
        if lat is None or lon is None:
            raise ValueError("latitude and longitude are required")
        
        logger.info(f"Processing weather data for {url} @ ({lat}, {lon})")
        
        # Get or create source
        source_id = get_or_create_source_id(cur, url)
        
        # Convert to MGRS and get/create location
        grid = latlon_to_mgrs(lat, lon)
        
        cur.execute("""
            INSERT INTO locations (latitude, longitude, mgrs_grid)
            VALUES (%s, %s, %s)
            ON CONFLICT (latitude, longitude) DO UPDATE 
            SET mgrs_grid = EXCLUDED.mgrs_grid
            RETURNING location_id
        """, (lat, lon, grid))
        location_id = cur.fetchone()[0]
        
        # Insert weather data
        insert_weather_data(cur, source_id, location_id, message_data)
        
        # Commit changes
        conn.commit()
        logger.info(f"Weather data stored successfully for {url}")

        check_pending_requests(message_data.get('latitude'), message_data.get('longitude'))
        
    except Exception as e:
        logger.error(f"ERROR while processing weather_data: {e}")
        import traceback
        traceback.print_exc()
        if 'conn' in locals() and conn:
            conn.rollback()
    finally:
        if 'conn' in locals() and conn:
            conn.close()

def check_pending_requests(lat, lon):
    """Check if any pending UI requests can now be fulfilled"""
    if not lat or not lon:
        return
    
    # Convert lat/lon to MGRS
    mgrs_grid = latlon_to_mgrs(lat, lon)
    
    # Find matching pending requests
    for request_id, request_data in list(pending_requests.items()):
        if request_data['grid'] == mgrs_grid:
            logger.info(f"Scraping complete for pending request {request_id}, forwarding to RAG")
            
            # Search database for the new data
            conn = get_db_connection()
            cur = conn.cursor()
            search_results = search_database(cur, mgrs_grid)
            conn.close()
            
            if search_results:
                # Send to RAG
                rag_request = {
                    'grid': mgrs_grid,
                    'data': search_results,
                    'query': 'Summarize weather and wave conditions',
                    'request_id': request_id
                }
                publisher.publish("rag.request", rag_request)
                logger.info(f"Forwarded {len(search_results)} results to RAG for request {request_id}")
            
            # Remove from pending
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

def handle_wave_data(response):
    #TODO parse and store wave data message
    pass

def handle_store_hash(message_data):
    try:
        logger.info(f"Received hash storage request")
        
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
        source_id = get_or_create_source_id(cur, url)
        
        # Convert to MGRS and get/create location
        mgrs_grid = latlon_to_mgrs(lat, lon)
        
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
        conn = get_db_connection()
        cur = conn.cursor()
        
        url = message_data['url']
        lat = message_data['latitude']
        lon = message_data['longitude']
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
        print(result)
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

    while True:
        time.sleep(1)

if __name__ == "__main__":
    main()
    # mgrs_coordinates = ""
    # ui_consumer(mgrs_coordinates)
