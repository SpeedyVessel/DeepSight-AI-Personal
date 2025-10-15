from uuid import uuid4
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import json, datetime as dt
import pika

# ---- constants (no envs) ----
RMQ_HOST = "rmq_broker"      # same host style as your scraper
UI_JOBS_QUEUE = "ui_jobs"    # NEW lane; scraper keeps website_data/new_hashes

app = FastAPI(
    title="DeepSight API",
    version="0.1.0",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)

def publish_ui_job(payload: dict):
    """Publish JSON to the ui_jobs queue (no envs, no durability flags)."""
    conn = pika.BlockingConnection(pika.ConnectionParameters(RMQ_HOST))
    ch = conn.channel()
    ch.queue_declare(queue=UI_JOBS_QUEUE)  # match teammate's receive.py (non-durable)
    ch.basic_publish(
        exchange="",
        routing_key=UI_JOBS_QUEUE,
        body=json.dumps(payload).encode("utf-8"),
        properties=pika.BasicProperties(content_type="application/json"),
    )
    conn.close()

@app.get("/health")
def health():
    return {"ok": True}

# ---------- Analyze (enqueue) ----------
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

# ---------- your demo endpoints (unchanged) ----------
JOBS = {}

@app.post("/grid/inspect")
def grid_inspect(grid: str):
    job_id = str(uuid4())
    JOBS[job_id] = {"grid": grid, "sections": {}}
    JOBS[job_id]["sections"]["risk_posture"] = {"status": "done", "data": "MEDIUM"}
    return {"job_id": job_id}

@app.get("/grid/{job_id}/status")
def grid_status(job_id: str):
    job = JOBS.get(job_id)
    if not job:
        raise HTTPException(404, "job not found")
    return job
