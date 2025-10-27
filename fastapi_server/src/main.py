from uuid import uuid4
from threading import Thread
import time, json, datetime as dt
import pika, logging, os, signal, sys
from rmq_client import Rmq_Publisher, Rmq_Receiver

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from contextlib import asynccontextmanager

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
    ]
)

#RMQ publisher setup
exchange_name = "events"
rmq_host = os.getenv('RMQ_HOST', 'rmq_broker')

# this object will be passed into your code.  allowing you to call publisher.publish(<routing_key>, dict[str, any]) 
# that's it for the publisher!
publisher = Rmq_Publisher(rmq_host, exchange_name)

# -------------------- RabbitMQ config --------------------
RMQ_HOST = "rmq_broker"
UI_JOBS_QUEUE = "ui_jobs"
UI_RESULTS_QUEUE = "ui_results"
GRID_SECTIONS_QUEUE = "grid_sections"  

# -------------------- In-memory stores -------------------
RESULTS: dict[str, dict] = {}
GRID_SECTIONS: dict[str, dict] = {}

# -------------------- Publisher --------------------------
def publish_ui_job(payload: dict):
    conn = pika.BlockingConnection(pika.ConnectionParameters(RMQ_HOST))
    ch = conn.channel()
    ch.queue_declare(queue=UI_JOBS_QUEUE)
    ch.basic_publish(
        exchange="",
        routing_key=UI_JOBS_QUEUE,
        body=json.dumps(payload).encode("utf-8"),
        properties=pika.BasicProperties(content_type="application/json"),
    )
    conn.close()

# -------------------- Consumer (background thread) -------

# Dictionaries of routing keys : handlers
    # Routing keys are messages you would like to receive.
    # handlers are any callable code (can be object, method, lambda etc)
    handlers = {
        "rag.process": process_rag_query,
        "rag.index": handle_indexing_request,
        "data.scraped": handle_indexing_request
    }

    # Dictionary of queue name : routing key
    # These are the queues you consume from, along with routing keys
    queue_bindings ={
        "rag_requests": "rag.process",
        "rag_data": "rag.index",
        "web_data": "data.scraped"
    }

    # This builds your receiver object, and will spawn a thread for each entry in your queue_bindings dictionary
    # Everytime you get a message it will be routed to the appropriate handler in your handlers dictionary
    receiver = Rmq_Receiver(rmq_host, exchange_name, queue_bindings, handlers)
    receiver.consume()

def _consume_forever():
    while True:
        try:
            conn = pika.BlockingConnection(pika.ConnectionParameters(RMQ_HOST))
            ch = conn.channel()
            ch.queue_declare(queue=UI_RESULTS_QUEUE)
            ch.queue_declare(queue=GRID_SECTIONS_QUEUE)
            ch.basic_qos(prefetch_count=20)

            def on_result(ch_, method, props, body):
                try:
                    msg = json.loads(body.decode("utf-8"))
                    print(msg)
                except Exception:
                    ch_.basic_ack(delivery_tag=method.delivery_tag)
                    return

                job_id = str(msg.get("job_id") or "")
                grid = (msg.get("grid") or "").strip().upper()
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
                        "updated_at": msg.get("updated_at") or dt.datetime.utcnow().isoformat() + "Z",
                    }
                if grid and sections:
                    GRID_SECTIONS[grid] = {
                        "grid": grid,
                        "sections": sections,
                        "updated_at": msg.get("updated_at") or dt.datetime.utcnow().isoformat() + "Z",
                    }
                ch_.basic_ack(delivery_tag=method.delivery_tag)

            def on_sections(ch_, method, props, body):
                try:
                    msg = json.loads(body.decode("utf-8"))
                except Exception:
                    ch_.basic_ack(delivery_tag=method.delivery_tag)
                    return

                grid = (msg.get("grid") or "").strip().upper()
                sections = msg.get("sections") or {}
                if grid and sections:
                    GRID_SECTIONS[grid] = {
                        "grid": grid,
                        "sections": sections,
                        "updated_at": msg.get("updated_at") or dt.datetime.utcnow().isoformat() + "Z",
                    }
                ch_.basic_ack(delivery_tag=method.delivery_tag)

            ch.basic_consume(queue=UI_RESULTS_QUEUE, on_message_callback=on_result, auto_ack=False)
            ch.basic_consume(queue=GRID_SECTIONS_QUEUE, on_message_callback=on_sections, auto_ack=False)

            print(" [*] API consumer listening on ui_results & grid_sections...")
            ch.start_consuming()

        except pika.exceptions.AMQPConnectionError as e:
            print(f"[rmq] connect failed: {e}; retrying in 3s")
            time.sleep(3)
        except Exception as e:
            print(f"[rmq] consumer error: {e}; restarting in 3s")
            time.sleep(3)

def shut_down(sig, frame):
     logging.info(f"Shutting down")
     publisher.close()
     sys.exit(0)

signal.signal(signal.SIGINT, shut_down)   # Ctrl+C
signal.signal(signal.SIGTERM, shut_down)  # Docker stop

# -------------------- Lifespan (replaces on_event) -------
@asynccontextmanager
async def lifespan(app: FastAPI):
    t = Thread(target=_consume_forever, daemon=True)  
    t.start()
    print("[startup] consumer thread started")
    yield
    print("[shutdown] app closing...")

# -------------------- FastAPI setup ----------------------
app = FastAPI(
    title="DeepSight API",
    version="0.1.0",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    lifespan=lifespan,                 
)

app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)

# -------------------- API: health ------------------------
@app.get("/health")
def health():
    return {"ok": True, "results_cached": len(RESULTS), "grids_cached": len(GRID_SECTIONS)}

# -------------------- API: enqueue analyze ----------------
class AnalyzeRequest(BaseModel):
    grid: str = Field(..., description="MGRS grid")
    query: str = Field(..., min_length=3, description="User question")

class AnalyzeQueuedResponse(BaseModel):
    job_id: str
    status: str = "QUEUED"

@app.post("/analyze", response_model=AnalyzeQueuedResponse)
async def analyze(body: AnalyzeRequest):
    grid = body.grid.strip().upper()
    query = body.query.strip()
    if not grid or not query:
        raise HTTPException(400, "grid and query required")

    job_id = str(uuid4())
    msg = {
        "job_id": job_id,
        "task": "analyze_coords",
        "created_at": dt.datetime.utcnow().isoformat() + "Z",
        "payload": {"grid": grid, "query": query},
        "version": 1,
    }
    publish_ui_job(msg)
    return AnalyzeQueuedResponse(job_id=job_id, status="QUEUED")

# -------------------- API: poll results -------------------
@app.get("/results/{job_id}")
def get_results(job_id: str):
    item = RESULTS.get(job_id)
    if not item:
        raise HTTPException(404, "result not ready")
    return item

@app.get("/grid/{grid}/sections")
def get_grid_sections(grid: str):
    grid = grid.strip().upper()
    item = GRID_SECTIONS.get(grid)
    return item["sections"] if item else {}
