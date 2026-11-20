from uuid import uuid4
from threading import Thread
import asyncio, time, json, datetime as dt
import pika, logging, os, signal, sys
import psycopg2
import mgrs
import math
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from .offline_tiles import router as offline_tile_router
from pydantic import BaseModel, Field
from contextlib import asynccontextmanager
import time
from fastapi import Request
from concurrent.futures import ProcessPoolExecutor


logging.basicConfig(
    level=logging.INFO,
    format='%(name)s - %(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
    ]
)
from rmq_client import Rmq_Publisher, Rmq_Receiver

logger = logging.getLogger("Fast_API")

#RMQ publisher setup
exchange_name = "events"
rmq_host = os.getenv('RMQ_HOST', 'rmq_broker')

max_retries = 10
retry_delay = 3

# Create one shared pool of worker processes when the server starts
# Splits work amongst multiple cores for slightly faster efficiency
cpu_executor = ProcessPoolExecutor(max_workers=4)

def process_incident_chunk(chunk_data):
    """Top-level helper to convert MGRS coordinates in a separate CPU process."""
    columns, rows = chunk_data
    converter = mgrs.MGRS()
    valid_incidents = []

    for row in rows:
        incident = dict(zip(columns, row))
        lat = incident.get("latitude")
        lon = incident.get("longitude")
        grid = incident.get("grid")

        if (lat is None or lon is None) and grid:
            try:
                clean_grid = "".join(grid.split()).upper()
                lat, lon = converter.toLatLon(clean_grid.encode())
                incident["latitude"] = lat
                incident["longitude"] = lon
            except Exception:
                continue

        if lat is not None and lon is not None:
            valid_incidents.append(incident)

    return valid_incidents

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

def get_db_connection():
    return psycopg2.connect(
        dbname = os.getenv("DB_NAME"),
        user = os.getenv("DB_USER"),
        password = os.getenv("DB_PASSWORD"),
        host = os.getenv("DB_HOST"),
        port = os.getenv("DB_PORT"),
    )

def on_result(msg):
    job_id = str(msg.get("job_id") or msg.get("request_id") or "")
    raw_grid = msg.get("grid") or ""
    grid = normalize_grid(raw_grid) or DEFAULT_GRID_KEY
    status = msg.get("status") or "DONE"
    summary = msg.get("summary")
    sections = msg.get("sections") or {}
    iso_now = dt.datetime.utcnow().isoformat() + "Z"

    if job_id:
        with RESULTS_LOCK:
            RESULTS[job_id] = {
                "job_id": job_id,
                "grid": grid,
                "status": status,
                "summary": summary,
                "sections": sections or None,
                "updated_at": msg.get("timestamp") or iso_now,
                "_cached_at": time.time()
            }
        
        # Set a SSE handler on a job if there is one waiting
        if job_id in PENDING and _loop:
            _loop.call_soon_threadsafe(PENDING[job_id].set)
            logger.info(f"[SSE] Signaled waiter for job_id={job_id}")
        else:
            logger.info(f"[SSE] Result stored for job_id={job_id}, no active waiter")
            
        # Automatically pops jobs from loop after TTL safely
        if _loop is not None:
            _loop.call_later(RESULTS_TTL_SECONDS, lambda jid: RESULTS.pop(jid, None) if jid in RESULTS else None, job_id)

    # Store sections even for non-coordinate queries under DEFAULT_GRID_KEY
    if sections:
        with GRID_LOCK:
            GRID_SECTIONS[grid] = {
                "grid": grid,
                "sections": sections,
                "updated_at": msg.get("timestamp") or iso_now,
                "_cached_at": time.time()
            }
        prune_grid_cache()


def on_sidebar(msg: dict):
    raw_grid = msg.get("grid") or ""
    grid = normalize_grid(raw_grid)
    if not grid:
        return
    
    #Building a clean object for UI
    weather_data = {
      "temperature_2m": msg.get("temperature_2m"),
      "apparent_temperature": msg.get("apparent_temperature"),
      "visibility": msg.get("visibility"),
      "wind_speed_10m": msg.get("wind_speed_10m"),
      "wind_gusts_10m": msg.get("wind_gusts_10m"), 
    }

    # Ignore totally empty payloads
    if all(v is None for v in weather_data.values()):
        return
    
    iso_now = dt.datetime.utcnow().isoformat() + "Z"

    with GRID_LOCK:
        existing = GRID_SECTIONS.get(grid, {}).get("sections", {})
        # Create a new copy rather than mutating nested dicts in-place
        merged_sections = dict(existing)
        merged_sections["weather"] = {"data": weather_data}

        GRID_SECTIONS[grid] = {
            "grid": grid,
            "sections": merged_sections,
            "updated_at": msg.get("timestamp") or iso_now,
            "_cached_at": time.time()
        }

    job_id = str(msg.get("job_id") or msg.get("request_id") or "")
    if job_id:
        with RESULTS_LOCK:
            if job_id in RESULTS:
                RESULTS[job_id]["sections"] = merged_sections
                
    prune_grid_cache()

    # Ignore totally empty payloads
    if all(v is None for v in weather_data.values()):
        return
    
    # Merge into existing sections for this grid
    existing_sections = GRID_SECTIONS.get(grid, {}).get("sections", {})
    existing_sections["weather"] = {"data": weather_data}

    GRID_SECTIONS[grid] = {
        "grid": grid,
        "sections": existing_sections,
        "updated_at":msg.get("timestamp") or dt.datetime.utcnow().isoformat() + "Z",
    }

    job_id = str(msg.get("job_id") or msg.get("request_id") or "")
    if job_id and job_id in RESULTS:
        RESULTS[job_id]["sections"] = existing_sections

def on_geocode_result(msg: dict):
    request_id = str(msg.get("request_id") or "")
    if not request_id:
        logger.warning("Received geocode result without request_id")
        return

    GEOCODE_RESULTS[request_id] = {
        "request_id": request_id,
        "grid": normalize_grid(msg.get("grid") or ""),
        "latitude": msg.get("latitude"),
        "longitude": msg.get("longitude"),
        "location": msg.get("location"),
    }

    logger.info(
        f"Geocode result stored for {request_id}: "
        f"{GEOCODE_RESULTS[request_id]['grid']}, "
    )

# -------------------- RabbitMQ config --------------------
RMQ_HOST = "rmq_broker"
UI_JOBS_QUEUE = "ui_jobs"
UI_RESULTS_QUEUE = "ui_results"
GRID_SECTIONS_QUEUE = "grid_sections"  

# -------------------- In-memory stores & Threading -------------------
import threading                        # threading imports Lock object for synchonizing RabbitMQ with FastAPI
from typing import Optional             # Optional allowed None to be accepted without throwing validation errors
from fastapi import Header, Response    # Header and Response enable FastAPI routes to read browser cache headers and send HTTP status codes

RESULTS: dict[str, dict] = {}
GRID_SECTIONS: dict[str, dict] = {}
GEOCODE_RESULTS: dict[str, dict] = {}
# these are for our SSE adoption. Pending: matches job_id's to asyncio flags
PENDING: dict[str, asyncio.Event] = {}
_loop: asyncio.AbstractEventLoop | None = None

# Locks for cross-thread dictionary safety
RESULTS_LOCK = threading.Lock()
GRID_LOCK = threading.Lock()

# Cache configurations
RESULTS_TTL_SECONDS = 600       # Keep jobs for 10 minutes
GRID_CACHE_TTL_SECONDS = 1800   # Keep weather/intel for 30 minutes
MAX_GRID_CACHE_SIZE = 1000      # Prevent runaway RAM usage
DEFAULT_GRID_KEY = "GLOBAL"     # Fallback for missing coordinates

def prune_grid_cache():
    """Remove expired entries or truncate to MAX_GRID_CACHE_SIZE."""
    now = time.time()
    with GRID_LOCK:
        # Delete expired records
        expired_keys = [
            k for k, v in GRID_SECTIONS.items() 
            if now - v.get("_cached_at", 0) > GRID_CACHE_TTL_SECONDS
        ]
        for k in expired_keys:
            GRID_SECTIONS.pop(k, None)
            
        # If still over capacity, evict oldest
        if len(GRID_SECTIONS) > MAX_GRID_CACHE_SIZE:
            sorted_keys = sorted(
                GRID_SECTIONS.keys(), 
                key=lambda k: GRID_SECTIONS[k].get("_cached_at", 0)
            )
            for k in sorted_keys[: len(GRID_SECTIONS) - MAX_GRID_CACHE_SIZE]:
                GRID_SECTIONS.pop(k, None)

# -------------------- Consumer (background thread) -------

# Dictionaries of routing keys : handlers
    # Routing keys are messages you would like to receive.
    # handlers are any callable code (can be object, method, lambda etc)
handlers = {
    "rag.response": on_result,
    "ui.sidebar": on_sidebar,
    "geocode.response": on_geocode_result,
}

    # Dictionary of queue name : routing key
    # These are the queues you consume from, along with routing keys
queue_bindings ={
    "results": "rag.response",
    "ui_sidebar": "ui.sidebar",
    "geocode_results": "geocode.response",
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

#------------------ Normalize Grid ----------------------
def normalize_grid(grid: Optional[str]) -> str:
    # Removes all white space from grid coordinate, returns empty if missing
    if not grid or not grid.strip():
        return ""
    return "".join(grid.split()).upper()

# -------------------- FastAPI setup ----------------------
app = FastAPI(
    title="DeepSight API",
    version="0.1.0",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",                 
)
#Register the offline map tile endpoints
app.include_router(offline_tile_router)

app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)

@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start_time = time.perf_counter()
    response = await call_next(request)
    process_time = time.perf_counter() - start_time
    
    # Logs the exact milliseconds it took the web server to process the request
    logger.info(f"Endpoint {request.url.path} responded in {process_time * 1000:.2f} ms")
    
    # Injects the time into the HTTP response header
    response.headers["X-Process-Time"] = str(process_time)
    return response

@app.on_event("startup")
async def _capture_loop():
    global _loop
    _loop = asyncio.get_running_loop()
# -------------------- API: health ------------------------
@app.get("/health")
def health():
    return {"ok": True, "results_cached": len(RESULTS), "grids_cached": len(GRID_SECTIONS)}

# -------------------- API: enqueue analyze ----------------
class AnalyzeRequest(BaseModel):
    grid: Optional[str] = Field(default=None, description="MGRS grid (optional)")
    query: str = Field(..., min_length=3, description="User question")

class GeoCodeRequest(BaseModel):
    location: str = Field(..., min_length=3, description="Region or location name")

class RouteIncidentRequest(BaseModel):
    coordinates: list[list[float]]
    radius_km: float = 10.0

class GeofenceRequest(BaseModel):
    coordinates: list[list[float]]

class MarkerIncidentRequest(BaseModel):
    latitude: float
    longitude: float
    radius_km: float = 25.0

class GeoCodeQueuedResponse(BaseModel):
    request_id: str
    status: str = "QUEUED"

class AnalyzeQueuedResponse(BaseModel):
    job_id: str
    status: str = "QUEUED"

@app.post("/analyze", response_model=AnalyzeQueuedResponse)
async def analyze(body: AnalyzeRequest):
    grid = normalize_grid(body.grid)
    query = body.query.strip()
    if not query:
        raise HTTPException(400, "Query cannot be empty")

    job_id = str(uuid4())
    msg = {
        "job_id": job_id,
        "task": "analyze_coords" if grid else "analyze_general",
        "created_at": dt.datetime.utcnow().isoformat() + "Z",
        "payload": {
            "grid": grid or DEFAULT_GRID_KEY, 
            "query": query
            },
        "request_id": job_id,
        "version": 1,
    }
        
    try:
        published = publisher.publish("user.input", msg)

        if not published:
            publisher.ensure_connection()
            await asyncio.sleep(3)
            published = publisher.publish("user.input", msg)      

        if not published:
            raise HTTPException(status_code = 503, detail = "Failed to queue request")

    except HTTPException:
        raise

    except Exception as e:
        logger.error(f"Failed to queue request: {e}")
        raise HTTPException(status_code = 503, detail = "Failed to queue request")
    
    return AnalyzeQueuedResponse(job_id=job_id, status="QUEUED")

@app.post("/geocode", response_model=GeoCodeQueuedResponse)
async def geocode(body: GeoCodeRequest):
    location = body.location.strip()

    if not location:
        raise HTTPException(400, "location required")

    request_id = str(uuid4())

    msg = {
        "request_id": request_id,
        "task": "ui_geocode",
        "parsed_data": {
            "location": {
                "latitude": 0.0,
                "longitude": 0.0,
                "precision_rating": "unknown",
                "location_description": location
            }
        },
        "timestamp": time.time()
    }
    try:
        published = publisher.publish(
            "rag.geo_estimate",
            msg,
            priority=10
        )

        if not published:
            raise HTTPException(status_code=503, detail="Failed to queue request")

    except HTTPException:
        raise

    except Exception as e:
        logger.error(f"Failed to queue geocoderequest: {e}")
        raise HTTPException(status_code=503, detail="Failed to queue geocode request")

    return GeoCodeQueuedResponse(request_id=request_id, status="QUEUED")

@app.get("/geocode/{request_id}")
def get_geocode_result(request_id: str):
    result = GEOCODE_RESULTS.get(request_id)

    if not result:
        return {"request_id": request_id, "status": "PENDING"}

    return {
        "request_id": request_id,
        "status": "DONE",
        "grid": result["grid"],
        "latitude": result["latitude"],
        "longitude": result["longitude"],
        "location": result["location"],
    }
# -------------------- API: SSE results -------------------
#currently have the timeout be 2 minutes, but basically opens a steam and waits for a response (SSE) vs polling
@app.get("/results/{job_id}/stream")
async def stream_result(job_id: str):
    async def event_generator():
        # Register the waiter FIRST, then check RESULTS, if on_result fires between the check and the register,
        # we'd wait forever on an event that never gets set.
        event = asyncio.Event()
        PENDING[job_id] = event
        try:
            if job_id in RESULTS:
                yield f"data: {json.dumps(RESULTS[job_id])}\n\n"
                return
            try:
                await asyncio.wait_for(event.wait(), timeout=120.0)
                logger.info(f"[SSE] Waiter woke up, sending result for job_id={job_id}")
                yield f"data: {json.dumps(RESULTS.get(job_id, {}))}\n\n"
            except asyncio.TimeoutError:
                logger.warning(f"[SSE] Timeout waiting for result for job_id={job_id}")
                yield "event: timeout\ndata: {}\n\n"
        finally:
            logger.info(f"[SSE] Cleaning up waiter for job_id={job_id}")
            PENDING.pop(job_id, None)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        # had some issues with testing, no buffering or caching our stream stops weird timeout behavior
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# currently unused and not working, paired to the publish_ui_sidebar method in data_processor
# if implemented in the future, should probably be converted to an SSE or similar pattern.
@app.get("/grid/{grid}/sections")
def get_grid_sections(grid: str):
    canonical = normalize_grid(grid) or DEFAULT_GRID_KEY
    with GRID_LOCK:
        item = GRID_SECTIONS.get(canonical)
        return item["sections"] if item else {}

#FastAPI endpoint retrieves piracy records from PostgreSQL and prepares them for geographic display in the frontend.
@app.get("/piracy/incidents")
def get_piracy_incidents():
    #Opens a connection to PostgreSQL
    conn = get_db_connection()
    #Creates a database cursor, this is what runs the SQL queries
    cur = conn.cursor()
    #Runs simple SQL query that counts every row in piracy_incidents table
    cur.execute("SELECT COUNT(*) FROM piracy_incidents;")
    #Gets that count and writes it to the FastAPI logs
    logger.info(f"FastAPI total piracy rows: {cur.fetchone()[0]}")

    cur.execute("""
        SELECT COUNT(*)
        FROM piracy_incidents
    """)
    logger.info(f"FastAPI piracy rows with coordinates: {cur.fetchone()[0]}")
    #Counts the number of piracy incidents that successfully match records in both: locations and sources
    cur.execute("""
        SELECT COUNT(*)
        FROM piracy_incidents pi
        JOIN locations l ON pi.location_id = l.location_id
        JOIN sources s ON pi.source_id = s.source_id
    """)
    #Logs how many incidents surive after the JOINs
    logger.info(f"FastAPI piracy rows after joins: {cur.fetchone()[0]}")
    #Asks PostgreSQL for information about the database connection
    cur.execute("""
    SELECT
        current_database(),
        current_schema(),
        inet_server_addr(),
        inet_server_port()
    """)

    #Logs internet status
    logger.info(f"FastAPI DB connection: {cur.fetchone()}")

    try:
        #Executes the SQL query that retrieves the incident data
        cur.execute("""
            SELECT
                pi.incident_id,
                pi.incident_date,
                pi.latitude,
                pi.longitude,
                pi.attack_type,
                pi.vessel_type,
                pi.vessel_name,
                pi.threat_level,
                pi.violence_level,
                pi.deaths,
                pi.injuries,
                pi.description,
                pi.parser_confidence,
                l.grid,
                s.url
            FROM piracy_incidents pi
            JOIN locations l ON pi.location_id = l.location_id
            JOIN sources s ON pi.source_id = s.source_id
            ORDER BY pi.incident_date DESC;
        """)

        #Retrieves every row returned by the query
        rows = cur.fetchall()
        #Logs how many rows the main query actually returned
        logger.info(f"Piracy incidents returned from DB: {len(rows)}")
        #Extracts SQL column names
        columns = [desc[0] for desc in cur.description]

        #Creates an empty list, only valid map-ready incidents will eventually be added to it
        incidents = []

        #Creates an MGRS converter object from the mgrs library
        converter = mgrs.MGRS()

        #Loops through every piracy incident returned by PostgreSQL
        for row in rows:
            #Converts the SQL row from a tuple into a dictionary
            incident = dict(zip(columns, row))

            #Pulls the three important location values out of the dictionary
            lat = incident.get("latitude")
            lon = incident.get("longitude")
            grid = incident.get("grid")

            #Checks if latitude or longitude is missing
            if (lat is None or lon is None) and grid:
                try:
                    #Normalizes the MGRS string
                    clean_grid = "".join(grid.split()).upper()
                    #Converts the cleaned MGRS coordinate into latitude and longitude
                    lat, lon = converter.toLatLon(clean_grid.encode())

                    #Stores the calculated latitude and longitude back inside the incident dictionary
                    incident["latitude"] = lat
                    incident["longitude"] = lon

                except Exception as e:
                    #Writes a warning to the log identifying: a bad MGRS grid, affected incident, or conversion error
                    logger.warning(
                        f"Failed to convert MGRS '{grid}' for incident "
                        f"{incident.get('incident_id')}: {e}"
                    )
                    #Skips this incident and moves to the next row
                    continue

            #Checks the coordinates one final time
            if lat is None or lon is None:
                #Skips the unusable incident
                continue

            #Adds the valid, map-ready incident to the final response list
            incidents.append(incident)

        #Returns the finished list to FastAPI
        return incidents

    except Exception as e:
        #Logs original error for debugging
        logger.error(f"Failed to read piracy incidents: {e}")
        raise HTTPException(
            status_code=500,
            detail="Failed to read piracy incidents"
        )

    finally:
        #Closes PostgreSQL cursor and connection. Prevents database resources from being left open
        cur.close()
        conn.close()


def lonlat_to_web_mercator(lon: float, lat: float):
    radius = 6378137.0

    x = radius * math.radians(lon)

    lat = max(min(lat, 85.05112878), -85.05112878)
    y = radius * math.log(
        math.tan(
            math.pi / 4
            + math.radians(lat) / 2
        )
    )

    return [x, y]

def distance_point_to_segment(px, py, ax, ay, bx, by):
    abx = bx - ax
    aby = by - ay

    if abx == 0 and aby == 0:
        return math.hypot(px - ax, py - ay)

    t = (
        ((px - ax) * abx + (py - ay) * aby)
        / (abx * abx + aby * aby)
    )

    t = max(0.0, min(1.0, t))

    closest_x = ax + t * abx
    closest_y = ay + t * aby

    return math.hypot(
        px - closest_x,
        py - closest_y
    )

#Endpoint filters piracy incidents based on a user-defined polygon
@app.post("/piracy/incidents/geofence")
def get_piracy_incidents_in_geofence(body: GeofenceRequest):
    #Converts every geofence coordinate from normal longitude/latitude into Web Mercator coordinates
    polygon = [
        lonlat_to_web_mercator(lon, lat)
        for lon, lat in body.coordinates
    ]
    #Checks if the polygon has enough points to actually form an area
    if len(polygon) < 3:
        raise HTTPException(
            status_code=400,
            detail="Geofence must contain at least 3 points"
        )
    #Calls existing piracy incident endpoint to retrieve the map-ready piracy records
    incidents = get_piracy_incidents()
    
    #A helper function where it takes one incident coordinate and determines if its inside the geofence polygon
    def point_in_polygon(lon: float, lat: float, polygon):
        inside = False
        #Sets j to the index of the final polygon point
        j = len(polygon) - 1
        #Loops through every polygon vertex, this examines one polygon edge at a time
        for i in range(len(polygon)):
            #Gets both the current polygon vertex (i) and the previous polygon vertex (j)
            xi, yi = polygon[i]
            xj, yj = polygon[j]

            #Begins calculating if a horizontal ray extending from the incident point crosses a polygon edge
            intersects = (
                #Checks if the two ends of the polygon edge lie on opposite sides of the test point's horizontal level
                ((yi > lat) != (yj > lat))
                and
                #Calculates the x-coordinate where the polygon edge crosses the same horizontal line as the incident point
                (
                    lon
                    < (xj - xi) * (lat - yi)
                    / ((yj - yi) or 1e-12)
                    + xi
                )
            )
            #Checks if the current edge crossed the ray
            if intersects:
                inside = not inside
                
            #Moves the previous point index forward
            j = i

        return inside
    #Starts list that will become the endpoint response
    return [
        incident
        for incident in incidents
        #Runs point_in_polygon check for each incident
        if point_in_polygon(
            #Converts the incident's longitude and latitude into Web Mercator coordinates
            *lonlat_to_web_mercator(
                float(incident["longitude"]),
                float(incident["latitude"]),
            ),
            polygon
        )
    ]

@app.post("/piracy/incidents/route")
def get_piracy_incidents_near_route(body: RouteIncidentRequest):
    if len(body.coordinates) < 2:
        raise HTTPException(
            status_code=400,
            detail="Route must contain at least 2 points"
        )

    route_points = [
        lonlat_to_web_mercator(lon, lat)
        for lon, lat in body.coordinates
    ]

    radius_meters = body.radius_km * 1000.0

    incidents = get_piracy_incidents()

    nearby_incidents = []

    for incident in incidents:
        incident_x, incident_y = lonlat_to_web_mercator(
            float(incident["longitude"]),
            float(incident["latitude"])
        )

        for i in range(len(route_points) - 1):
            ax, ay = route_points[i]
            bx, by = route_points[i + 1]

            distance = distance_point_to_segment(
                incident_x,
                incident_y,
                ax,
                ay,
                bx,
                by
            )

            if distance <= radius_meters:
                nearby_incidents.append(incident)
                break

    return nearby_incidents

#Creates a FastAPI endpoint that gets called when the frontend tries a regular map marker search
@app.post("/piracy/incidents/near")
def get_piracy_incidents_near_marker(body: MarkerIncidentRequest):
    #Loads all usable piracy incidents from PostgreSQL
    incidents = get_piracy_incidents()

    #Pulls the markers location and search radius
    marker_lat = body.latitude
    marker_lon = body.longitude
    radius_km = body.radius_km

    #Creates a helper function that calculates the real-world distance between two latitude/longitude points
    def haversine_km(
        lat1: float,
        lon1: float,
        lat2: float,
        lon2: float
    ) -> float:
        earth_radius_km = 6371.0088

        #Converts both latitudes from degrees into radians
        lat1_rad = math.radians(lat1)
        lat2_rad = math.radians(lat2)

        #Calculates the difference between the two locations in latitude and longitude
        delta_lat = math.radians(lat2 - lat1)
        delta_lon = math.radians(lon2 - lon1)

        #Determines how far apart the two points are across the curved surface of the Earth
        a = (
            math.sin(delta_lat / 2) ** 2
            + math.cos(lat1_rad)
            * math.cos(lat2_rad)
            * math.sin(delta_lon / 2) ** 2
        )

        #Calculates the angular distance between the two points
        c = 2 * math.atan2(
            math.sqrt(a),
            math.sqrt(1 - a)
        )

        #Converts that angular distance into actual kilometers
        return earth_radius_km * c

    nearby_incidents = []

    for incident in incidents:
        #Gets each incident's latitude and longitude
        incident_lat = incident.get("latitude")
        incident_lon = incident.get("longitude")

        #If an incident has no usable coordinaes, skip it
        if incident_lat is None or incident_lon is None:
            continue

        #Calculates the distance between the selected marker and the current piracy incident
        distance_km = haversine_km(
            marker_lat,
            marker_lon,
            float(incident_lat),
            float(incident_lon)
        )

        #If the incident is inside the search radius, the incident is added to the marker
        if distance_km <= radius_km:
            nearby_incidents.append(incident)

    logger.info(
        f"Marker incident search returned "
        f"{len(nearby_incidents)} incidents "
        f"within {radius_km} km"
    )

    #Sends the matching piracy incidents back to the frontend
    return nearby_incidents