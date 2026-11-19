import os
import json
from datetime import datetime, timezone
from decimal import Decimal
import pika
import pandas as pd
import time
import logging, signal, sys, threading
import uuid
from src.db_access import DB_Access

# TODO: implement a dynamic tool selection based on the query


# ------------------------------------------------- Logging ------------------------------------------------------------ #
logging.basicConfig(
    level=logging.INFO,
    format='%(name)s - %(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(),]
)
from rmq_client import Rmq_Publisher, Rmq_Receiver

# ------------------------------------------------- Database ------------------------------------------------------------ #
logger = logging.getLogger("Data_Processor")
db_access = DB_Access()

# Database initialization must be run separately.
# db_access.init_database()

# ------------------------------------------------- RMQ Publisher ------------------------------------------------------------ #
# This object will be callable within the rest of your script.
# You call publisher.publish(<routing_key>, dict[str, any])

publisher = None

def connect_rabbitmq_publisher(
    rmq_host,
    exchange_name,
    max_retries=10,
    retry_delay=3
):
    """Connect to RabbitMQ with retries."""

    for attempt in range(max_retries):
        try:
            logger.info(
                f"Attempt {attempt + 1}/{max_retries}: "
                f"Connecting to RabbitMQ at {rmq_host}..."
            )

            new_publisher = Rmq_Publisher(
                rmq_host,
                exchange_name
            )

            logger.info(
                "Connected to RabbitMQ successfully!"
            )

            return new_publisher

        except Exception as e:
            if attempt < max_retries - 1:
                logger.warning(
                    f"Connection failed: {e}. "
                    f"Retrying in {retry_delay}s..."
                )
                time.sleep(retry_delay)
            else:
                logger.error(
                    "Max retries reached. "
                    "Could not connect to RabbitMQ."
                )
                raise


# ------------------------------------------------------- RMQ Handlers ------------------------------------------------------- #

def handle_ui_jobs(message_data):
    """Handle UI request for a grid"""
    payload = message_data.get('payload', {})
    grid = payload.get('grid')
    prompt = payload.get('query')
    request_id = message_data.get('request_id')

    if not grid:
        logger.error("Missing required fields: payload.grid")
        return

    #Was originally on line 58
    #Would try to remove spaces from grid but if there was no grid it would return None which would crash
    #Now t verifies a grid actually exists before removing the spaces
    grid = grid.replace(' ', '')
    try:
        location_id = db_access.insert_location(grid)
        reading_count = db_access.check_for_scraped_data(location_id)
    except Exception as e:
        logger.exception(f"Database query failed: {e}")
        send_error_response('Database error', request_id)
        return
    if reading_count > 0:
        logger.info(f"Location found: location_id={location_id}")
        handle_existing_location(grid, prompt, request_id)
    else:
        logger.info(f"No data for grid {grid}, sending to scraper")
        handle_new_location(grid, prompt, request_id)

def handle_weather_data(message_data):
    """Handle incoming weather data"""
    logger.info(f" [x] Receiving weather data")

    url = message_data.get('url', 'unknown_source')
    grid = message_data.get('grid')
    request_id = message_data.get('request_id')

    if request_id is not None:
        logger.info(f"This weather data was being waited on by request: {request_id}")

    source_id = db_access.get_source_id(url)
    if source_id is None:
        source_id = db_access.insert_data_source(url)

    location_id = db_access.get_location_id(grid)
    if location_id is None:
        location_id = db_access.insert_location(grid)
    
    hash = db_access.get_hash_by_url_grid(source_id, location_id)
    hash_id = None
    if hash is not None:
        hash_id = hash[0]

    if hash_id is None:
        logger.warning(f"Hash not found yet for {url} @ {grid} - hash handler may not have run yet, republishing message to newdata.weather")
        # Republish message to queue to retry later
        publisher.ensure_connection()
        time.sleep(3)
        publisher.publish("newdata.weather", message_data)
        return
    else:
        hash_id = hash[0]
    db_access.insert_weather_data(source_id, location_id, hash_id, message_data)
    logger.info(f" [x] Weather data stored successfully for {grid} from {url}")

    if both_data_ready(grid):
        rag_data = build_rag_dataset(grid)
        publisher.publish('rag.index', rag_data)
        logger.info(f" [x] Weather and Wave data for {grid} sent to RAG for indexing")

    if request_id:
        db_access.update_pending_request(request_id, True, False)
        check_pending_requests(request_id)

def handle_wave_data(message_data):
    """Handle incoming wave data"""
    logger.info(f" [x] Receiving wave data")

    url = message_data.get('url', 'unknown_source')
    grid = message_data.get('grid')
    request_id = message_data.get('request_id')

    if request_id is not None:
        logger.info(f"This wave data was being waited on by request: {request_id}")

    source_id = db_access.get_source_id(url)
    if source_id is None:
        source_id = db_access.insert_data_source(url)

    location_id = db_access.get_location_id(grid)
    if location_id is None:
        location_id = db_access.insert_location(grid)

    hash = db_access.get_hash_by_url_grid(source_id, location_id)
    hash_id = None
    if hash is not None:
        hash_id = hash[0]

    if hash_id is None:
        logger.warning(f"Hash not found yet for {url} @ {grid} - hash handler may not have run yet, republishing message to newdata.wave")
        # Republish message to queue to retry later
        publisher.ensure_connection()
        time.sleep(3)
        publisher.publish("newdata.wave", message_data)
        return
    
    
    wave_inserted = db_access.insert_wave_data(
        source_id,
        location_id,
        hash_id,
        message_data
    )

    #Originally did not have this so if there was no wave data it would continue processing even if no valid data was stored
    if not wave_inserted:
        logger.warning(
            f"No valid wave data stored for {grid}; "
            "pending request will not be marked complete."
        )
        return

    logger.info(f" [x] Wave data stored successfully for {grid} from {url}")

    if both_data_ready(grid):
        rag_data = build_rag_dataset(grid)
        publisher.publish('rag.index', rag_data)
        logger.info(f" [x] Weather and Wave data for {grid} sent to RAG for indexing")
    
    if request_id:
        db_access.update_pending_request(request_id, False, True)
        check_pending_requests(request_id)


def handle_piracy_parsed(message_data):
    """Handle structured piracy data back from RAG consumer after Mistral parsing"""
    logger.info(f" [x] Receiving parsed piracy data from RAG")

    grid = message_data.get('grid')
    url = message_data.get('url', 'unknown_source')
    parsed_data = message_data.get('parsed_data', {})

    if not parsed_data:
        logger.warning("handle_piracy_parsed: empty parsed_data, skipping.")
        return

    # AI-Generated: Check for parsing errors indicated by the LLM and log a warning if found, skipping database insert for this record. 
    # This allows us to avoid storing potentially unreliable data while still tracking that an attempt was made to parse this incident.
    if parsed_data.get('parse_error'):
        logger.warning(
            "handle_piracy_parsed: parse_error for grid %s, skipping insert. Reason: %s",
            grid,
            parsed_data.get('parse_error_reason', 'unknown parse failure')
        )
        return

    # small skip for incidents that have wonky dates so I can end-to-end test while that's being worked out                      incident_date = parsed_data.get('incident_date')
    incident_date = parsed_data.get('incident_date')
    if not incident_date:
        logger.warning("handle_piracy_parsed: skipping record with missing incident_date")
        return
    try:
        datetime.fromisoformat(incident_date.replace('Z', '+00:00'))
    except (ValueError, AttributeError):
        logger.warning(f"handle_piracy_parsed: skipping record with wonky incident_date='{incident_date}'")
        return

    source_id = db_access.get_source_id(url)
    if source_id is None:
        source_id = db_access.insert_data_source(url)

    location_id = db_access.get_location_id(grid)
    if location_id is None:
        location_id = db_access.insert_location(grid)

    # Retrieve the SHA-256 hash created by the piracy parser.
    
    # Get the content hash from the piracy parser
    content_hash = parsed_data.get("hash_id")

    if not content_hash:
        logger.warning(
            "Missing piracy content hash; skipping incident."
        )
        return

    # Get or create the source hash record
    # without overwriting an existing hash
    hash_id = db_access.get_or_create_piracy_hash_id(
        source_id,
        location_id
    )

    # Same source + same report = same incident ID.
    incident_id = str(
        uuid.uuid5(
            uuid.NAMESPACE_URL, 
            f"{url}|{content_hash}"
        )
    )   

    parsed_at = message_data.get('timestamp')
    
    # Insert piracy incident into PostgreSQL
    inserted = db_access.insert_piracy_data(
        source_id,
        location_id,
        hash_id,
        incident_id,
        parsed_data,
        parsed_at
    )

    # Skip duplicate incidents
    if not inserted:
        logger.info(
            f" [=] Duplicate piracy incident skipped: {incident_id}"
        )
        return

    logger.info(f" [x] Piracy incident stored for {grid}")

    # Only index newly inserted incidents in RAG
    rag_data = build_piracy_rag_dataset(incident_id)

    if rag_data:
        publisher.publish('rag.index', rag_data)
        logger.info(
            f" [x] Piracy data for {grid} sent to RAG for indexing"
        )






def handle_store_hash(message_data):
    """handle hash storage message"""
    logger.info(f" [x] Received hashes from Webscraper: \n Message type: {type(message_data)}")
    
    # Extract required fields
    url = message_data.get('url')
    new_hash = message_data.get('hash')
    grid = message_data.get('grid')
    logger.info(f"Storing hash for {url} @ ({grid}): {new_hash[:8]}...")
    try:
        # Get or create source
        source_id = db_access.get_source_id(url)
        if source_id is None:
            source_id = db_access.insert_data_source(url)

        # Get location (UI must create it first)
        location_id = db_access.get_location_id(grid)
        if location_id is None:
            location_id = db_access.insert_location(grid)

    except Exception as e:
            logger.error(f"Failed to store hash: {e}")
            return


    hash_id = db_access.insert_or_updated_hash(source_id, location_id, new_hash)

    logger.info(f" [x] Hash stored successfully (hash_id: {hash_id})")
    return hash_id

def handle_get_hash(message_data):
    """Handle hash lookup message"""
    logger.info(f" [x] Received hash request from Webscraper: \n Message type: {type(message_data)}")
    try:
        url = message_data.get('url')
        grid = message_data.get('grid')
        reply_to = message_data.get('reply_to')

        # Get or create source
        source_id = db_access.get_source_id(url)
        if source_id is None:
            source_id = db_access.insert_data_source(url)

        # Get location (UI must create it first)
        location_id = db_access.get_location_id(grid)
        if location_id is None:
            location_id = db_access.insert_location(grid)
        result = db_access.get_hash_by_url_grid(source_id, location_id)
    except Exception as e:
        logger.error(f"Failed to retrieve hash: {e}")
        raise

    if result:
        hash_id, stored_hash, last_updated = result
        response = {
            'url': url,
            'grid': grid,
            'hash': stored_hash,
            'last_updated': last_updated.isoformat(),
            'found': True
        }
        logger.info(f"Hash retrieved: {url} @ ({grid}) -> {stored_hash[:8]}...")
    else:
        response = {
            'url': url,
            'grid': grid,
            'hash': None,
            'found': False
        }
        logger.info(f"No hash found for: {url} @ ({grid})")
    # Publish response back to webscraper
    try:
        publisher.publish(reply_to, data=response)        
    except:
        publisher.ensure_connection()
        time.sleep(3)
        publisher.publish(reply_to, data=response)
    return response

def handle_rag_response(response):
    """Handle response from RAG"""
    logger.info(f" [x] Received response from LLM: \n Message type: {type(response)}")
    mgrs_filter = response.get('grid', '')
    user_prompt = response.get('original_prompt', '')
    llm_answer = response.get('summary', '')
    request_id = response.get('request_id', '')

    logger.info(f"LLM Response: {llm_answer}")
    
    db_access.insert_llm_response(mgrs_filter, user_prompt, llm_answer, request_id)
    print(f" Stored LLM response for grid '{mgrs_filter}' in llm_responses table.")

# -- Workflow helpers -- 

def handle_existing_location(grid, prompt, request_id):
    """Use existing/already-scraped data for grid"""
    search_results = build_rag_dataset(grid)
    if search_results:
        logger.info(f"Found {len(search_results)} records, sending to RAG")
        publish_ui_sidebar(grid, request_id)
        publish_rag_request(grid, prompt, request_id)
    else:
        logger.info(f"No recent data for {grid}, sending to scraper")
        handle_new_location(grid, prompt, request_id)

# Old handle_new_location, before dynamic too selection was implemented. Keeping it commented out for reference in case we need to revert:
# def handle_new_location(grid, prompt, request_id):
#     """Trigger scrapers for grids with no stored data"""
#     scrape_request = {"grid": grid,"request_id": request_id}
#     try:
#         publisher.ensure_connection()
#         time.sleep(3)
#         publisher.publish("scrape.weather", scrape_request)
#         publisher.publish("scrape.wave", scrape_request)
#     except Exception as e:
#         logger.error(f"Failed to trigger scrapers: {e}")
#         send_error_response("Failed to start data collection", request_id)

#     db_access.insert_pending_request(grid, prompt, request_id)


#New handle_new_location and select_tools funtions: Not actuall implemented yet, just an idea
#TODO: Change request handler to reflect select_tools function


#New handle_new_location with dynamic tool selection based on the prompt.
def handle_new_location(grid, prompt, request_id):
    """Trigger the scraper tools needed for the user's request."""

    scrape_request = {
        "grid": grid,
        "request_id": request_id
    }

    selected_tools = select_tools(prompt)

    logger.info(
        f"Selected scraper tools for '{prompt}': {selected_tools}"
    )
    db_access.insert_pending_request(
        grid,
        prompt,
        request_id
        #, selected_tools
    )
    try:
        for tool in selected_tools:
            publisher.publish(tool, scrape_request)

    except Exception as e:
        logger.error(f"Failed to trigger scrapers: {e}")
        send_error_response(
            "Failed to start data collection",
            request_id
        )



#Function to select tools--------------------------------------------
def select_tools(prompt):
    """Select which scraper(s) are needed based on the user's query."""
    query = (prompt or "").lower()

    tools = []
#Is there spell-checking in prompt? If not, add it.
    if any(word in query for word in [
        "weather", "temperature", "wind",
        "visibility", "pressure", "rain", "forecast"
    ]):
        tools.append("scrape.weather")

    if any(word in query for word in [
        "wave", "waves", "swell",
        "sea state", "current"
    ]):
        tools.append("scrape.wave")

    # Default to existing behavior for ambiguous queries
    if not tools:
        tools = ["scrape.weather", "scrape.wave"]

    return tools or ["scrape.weather", "scrape.wave"]
#-----------------------------------------------------------------------
#Delete "or ["scrape.weather", "scrape.wave"]" above





#Commented additions/changes for dynamic tool selection.
def check_pending_requests(request_id):
    """Check whether all scraper tools required for this request have completed."""

    request = db_access.get_pending_request(request_id)

    if not request:
        return

    grid, prompt, weather_done, wave_done = request

    selected_tools = select_tools(prompt)

    weather_required = "scrape.weather" in selected_tools
    wave_required = "scrape.wave" in selected_tools

    weather_complete = not weather_required or weather_done
    wave_complete = not wave_required or wave_done

    if weather_complete and wave_complete:
        logger.info(f"All required scraper tools completed for {request_id}")

        handle_existing_location(grid, prompt, request_id)
        db_access.delete_pending_request(request_id)

def convert_decimals(data):
    """Convert Decimal objects to float for JSON serialization"""
    if isinstance(data, list):
        return [convert_decimals(item) for item in data]
    elif isinstance(data, tuple):
        return tuple(convert_decimals(item) for item in data)
    elif isinstance(data, Decimal):
        return float(data)
    elif isinstance(data, datetime):
        return data.isoformat()
    return data

def publish_rag_request(grid, prompt, request_id):
    """Publish request to RAG system"""
    logger.info("++++++++++++++++++++++++++++++++++++++++++++++")
    rag_request = {'grid': grid,'prompt': prompt,'request_id': request_id}
    try:
        publisher.publish("rag.process", rag_request, priority=10)
    except Exception as e:
        logger.error(f"Failed to publish RAG request: {e}")
        send_error_response('Failed to process request', request_id)

def publish_ui_sidebar(grid, request_id):
    try:
        location_id = db_access.get_location_id(grid)
        if location_id is None:
            logger.warning(f"No location found for sidebar request: {grid}")
            return
        results, columns = db_access.get_weather_data(location_id)

        if not results:
            logger.warning(f"No weather data available yet for sildebar: {grid}")
            return
        latest_row = results[-1]
        data_dict = dict(zip(columns, convert_decimals(latest_row)))

        # TODO will need to work with front end people to see if I can just add piracy data to this dic or something new
        sidebar_payload = {
            "request_id": request_id,
            "grid": grid,
            "temperature_2m": data_dict.get("temperature_2m"),
            "apparent_temperature": data_dict.get("apparent_temperature"),
            "visibility": data_dict.get("visibility"),
            "wind_speed_10m": data_dict.get("wind_speed_10m"),
            "wind_gusts_10m": data_dict.get("wind_gusts_10m"),
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

        logger.info(f"[+] Publishing sidebar data for {grid}")
        logger.info(f"Sidebar payload: {sidebar_payload}")
        publisher.publish("ui.sidebar", sidebar_payload)

    except Exception as e:
        logger.error(f"Failed to publish sidebar data for {grid}: {e}")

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

def build_rag_dataset(grid):
    """Fetch all weather and wave records for a grid"""
    logger.info(f"\n--- Searching for MGRS grid beginning with '{grid}' ---")
    
    # 1. Check if location exists
    location_id = db_access.get_location_id(grid)
    logger.info(f"Location found: {location_id}")
    if location_id is None:
        logger.warning(f"No location found for grid '{grid}'")
        return []

    results, columns = db_access.get_weather_data(location_id)
    combined_data = []
    weather_dict = None
    for row in results:
        row_data = convert_decimals(row)
        weather_dict = dict(zip(columns, row_data))
    if weather_dict:    
        combined_data.append(weather_dict)

    wave_results, wave_columns = db_access.get_wave_data(location_id)
    wave_dict = None
    for row in wave_results:
        row_data = convert_decimals(row)
        wave_dict = dict(zip(wave_columns, row_data))
    if wave_dict:
        combined_data.append(wave_dict)

    if not combined_data:
        logger.info(f"No records found matching '{grid}'.")
    else:
        logger.info(f"Num data being sent to RAG: {len(combined_data)}")
        logger.info(f"Data being sent to RAG: {combined_data}")

    return combined_data

def both_data_ready(grid):
    """Returns True if weather and wave data is ready, else False to help with extraneous indexing requests"""
    location_id = db_access.get_location_id(grid)
    if location_id is None:
        return False
    weather_results, _ = db_access.get_weather_data(location_id)
    wave_results, _ = db_access.get_wave_data(location_id)
    return bool(weather_results) and bool(wave_results)

def build_piracy_rag_dataset(incident_id):
    """Fetch piracy incidents for a location to send to RAG"""
    results, columns = db_access.get_piracy_data(incident_id)
    if not results or not columns:
        return []
    return [dict(zip(columns, convert_decimals(row))) for row in results]

#This function was needed because adding piracy support to RAG did not automatically
#index incidents that were already in the database. It retrieves every
#existing piracy incident and republishes it through the rag.index RabbitMQ route
#so the RAG/vector database can be rebuilt with the complete piracy dataset.
def reindex_all_piracy_incidents():
    logger.info("Starting piracy RAG re-index...")

    conn = db_access.get_db_connection()
    cur = conn.cursor()

    try:
        cur.execute("""
            SELECT incident_id
            FROM piracy_incidents
            ORDER BY incident_date;
        """)

        #Gets the ID of every piracy incident currently stored in PostgreSQL
        incident_ids = [
            row[0]
            for row in cur.fetchall()
        ]

        #Prints how many incidents were found
        logger.info(
            f"Found {len(incident_ids)} piracy incidents to re-index"
        )

        #Creates a counter so you can keep track of how many incidents were actually published
        indexed_count = 0

        for incident_id in incident_ids:
            #For each ID call existing helper
            rag_data = build_piracy_rag_dataset(incident_id)

            #If that incident can't produce usable RAG data, skip it instead of publishing an empty message
            if not rag_data:
                continue

            #Sends the incident through RabbitMQ using the routing key "rag.index"
            #The RAG consumer listening can then take that piracy record and add/update it in the vector database
            publisher.publish(
                "rag.index",
                rag_data
            )

            #If incident was successfully published, increase the counter
            indexed_count += 1

        logger.info(
            f"Piracy RAG re-index complete: "
            f"{indexed_count} incidents published"
        )

    #Closes the PostgreSQL cursor and connection so database resources aren't left unused
    finally:
        cur.close()
        conn.close()

# ------------------------------------------------- Main Method --------------------------------------------- #


def main():
    global publisher

    # Step 1: Verify PostgreSQL
    db_access.verify_database_schema()

    logger.info(
        "PostgreSQL database verified successfully."
    )

    # Step 2: Configure RabbitMQ
    exchange_name = "events"
    rmq_host = os.getenv(
        "RMQ_HOST",
        "rmq_broker"
    )

    # Step 3: Connect to RabbitMQ
    publisher = connect_rabbitmq_publisher(
        rmq_host,
        exchange_name
    )
    
    #When data processor starts, the line below will take all existing piracy incidents are republish them to RAG.
    #After it is filled once, re-comment so you don't unnecessarily re-index thousands of incidents each time Docker restarts.
    # reindex_all_piracy_incidents()

    # Dictionaries of routing keys : handlers
    # Routing keys are messages you would like to receive.
    # handlers are any callable code (can be object, method, lambda etc)
    handlers = {
        "user.input": handle_ui_jobs,
        "rag.response": handle_rag_response,
        "newdata.weather": handle_weather_data,
        "newdata.wave": handle_wave_data,
        "piracy.parsed": handle_piracy_parsed,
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
        "piracy_parsed": "piracy.parsed",
        "new_hashes": "hash.store",
        "hash_request": "hash.request"
    }

    # This builds your receiver object and will spawn a thread for each entry in your queue_bindings dictionary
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
