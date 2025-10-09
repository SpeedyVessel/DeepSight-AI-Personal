from uuid import uuid4
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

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

@app.get("/health")
def health():
    return {"ok": True}

@app.post("/hello")
def hello():
    return {"message": "Printed to backend"}

class AnalyzeRequest(BaseModel):
    grid: str = Field(..., description="MGRS grid")
    query: str = Field(..., min_length=3, description="User question")

class AnalyzeResponse(BaseModel):
    grid: str
    summary: str

@app.post("/analyze", response_model=AnalyzeResponse)
async def analyze(body: AnalyzeRequest):
    grid = body.grid.strip().upper()
    query = body.query.strip()
    if not grid or not query:
        raise HTTPException(400, "grid and query required")
    return AnalyzeResponse(grid=grid, summary=f'got it: "{query}" @ {grid}')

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
