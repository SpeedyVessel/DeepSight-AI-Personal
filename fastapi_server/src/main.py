from uuid import uuid4
from threading import Thread
import asyncio, time, json, datetime as dt
import pika, logging, os, signal, sys

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from contextlib import asynccontextmanager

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


def on_result(msg):
    job_id = str(msg.get("job_id") or msg.get("request_id") or "")
    grid = normalize_grid(msg.get("grid") or "")
    status = msg.get("status") or "DONE"
    summary = msg.get("summary")
    sections = msg.get("sections") or {}

    if job_id:
        RESULTS[job_id] = {
            "job_id": job_id,
            "grid": grid,
            "status": status,
            "summary": summary,
            "sections": sections or None,
            "updated_at": msg.get("timestamp") or dt.datetime.utcnow().isoformat() + "Z",
        }
        # Set a SSE handler on a job if there is one waiting
        if job_id in PENDING and _loop:
            _loop.call_soon_threadsafe(PENDING[job_id].set)
            logger.info(f"[SSE] Signaled waiter for job_id={job_id}")
        else:
            logger.info(f"[SSE] Result stored for job_id={job_id}, no active waiter")
        # Automatically pops jobs from loop after 5 minutes
        if _loop is not None:
            _loop.call_later(300,RESULTS.pop, job_id, None)
    if grid and sections:
        GRID_SECTIONS[grid] = {
            "grid": grid,
            "sections": sections,
            "updated_at": msg.get("timestamp") or dt.datetime.utcnow().isoformat() + "Z",
        }
                    

def on_sidebar(msg: dict):
    grid = normalize_grid(msg.get("grid") or "")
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

# -------------------- In-memory stores -------------------
RESULTS: dict[str, dict] = {}
GRID_SECTIONS: dict[str, dict] = {}
GEOCODE_RESULTS: dict[str, dict] = {}
# these are for our SSE adoption. Pending: matches job_id's to asyncio flags
PENDING: dict[str, asyncio.Event] = {}
# _loop is used for our async (fastAPI) and rabitMMQ thread communicaiton (I think of it like a thread queue)
_loop: asyncio.AbstractEventLoop | None = None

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
def normalize_grid(grid: str) -> str:
    # Removes all white space from grid coordinate 
    # Example: ' 32 TKT 9876 5432 ' -> '32TKT98765432'
    if not grid:
        return ""
    return "" .join(grid.split()).upper()

# -------------------- FastAPI setup ----------------------
app = FastAPI(
    title="DeepSight API",
    version="0.1.0",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",                 
)

app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)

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
    grid: str = Field(..., description="MGRS grid")
    query: str = Field(..., min_length=3, description="User question")

class GeoCodeRequest(BaseModel):
    location: str = Field(..., min_length=3, description="Region or location name")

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
    if not grid or not query:
        raise HTTPException(400, "grid and query required")

    job_id = str(uuid4())
    msg = {
        "job_id": job_id,
        "task": "analyze_coords",
        "created_at": dt.datetime.utcnow().isoformat() + "Z",
        "payload": {
            "grid": grid, 
            "query": query
            },
        "request_id": job_id,
        "version": 1,
    }
        
    try:
        published = publisher.publish("user.input", msg)

        if not published:
            publisher.ensure_connection()
            time.sleep(3)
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
    grid = normalize_grid(grid)
    item = GRID_SECTIONS.get(grid)
    return item["sections"] if item else {}
