from uuid import uuid4
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
import os, json, datetime as dt
import pika 


app = FastAPI(
    title="DeepSight API",
    version="0.1.0",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
    redoc_url=None,
)

app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"]
)
RMQ_HOST = os.getenv("RMQ_Host", "rmq_broker")
UI_JOBS_QUEUE = os.getenv("UI_JOBS_QUEUE", "ui_jobs")

def publish_ui_job(payload:dict):
    params = pika.ConnectionParameters(RMQ_HOST)
    conn = pika.BlockingConnection(params)
    ch = conn.channel()

    ch.queu_declare(queue=UI_JOBS_QUEUE, durable=True)
    ch.basic_publish(
        exchange="",
        routing_key=UI_JOBS_QUEUE,
        body=json.dumps(payload).encode("uft-8"),
        properties=pika.BasicProperties(
            delivery_mode=2,
            content_type="application/jason"
        )
    )
    conn.close()
    
@app.get("/health")
def health():
    return {"ok": True}


class AnalyzeRequest(BaseModel):
    grid: str = Field(..., description="MGRS grid")
    query: str = Field(..., min_length=3, description="User question")

class AnalyzeQueuedResponse(BaseModel):
    grid: str
    summary: str = "QUEUED"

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
    # Frontend can now poll your status endpoint(s)
    return AnalyzeQueuedResponse(job_id=job_id, status="QUEUED")
   

JOBS = {}

@app.post("/grid/inspect")
def grid_inspect(grid: str):
  job_id = str(uuid4())
  # seed with empty sections
  JOBS[job_id] = {"grid": grid, "sections": {}}
  # simulate data becoming available later
  JOBS[job_id]["sections"]["risk_posture"] = {"status":"done","data":"MEDIUM"}
  return {"job_id": job_id}

@app.get("/grid/{job_id}/status")
def grid_status(job_id: str):
  job = JOBS.get(job_id)
  if not job: raise HTTPException(404, "job not found")
  return job
