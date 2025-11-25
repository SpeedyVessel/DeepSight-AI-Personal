The FastAPI server acts as the central orchestrator for the DeepSight AI system. It exposes REST endpoints used by the UI, manages job lifecycle and result caching, and coordinates with RabbitMQ to route analysis requests and sidebar update messages. This service does not perform analysis itself; instead, it queues tasks and processes asynchronous responses from downstream workers (RAG pipeline, scrapers, data processors).

The server maintains two in-memory stores:

RESULTS – keyed by job_id, containing full analysis results

GRID_SECTIONS – keyed by normalized grid coordinates, containing latest sidebar intelligence panel data

These stores are surfaced to the UI through dedicated REST routes.

High-Level Architecture

Key Responsibilities

	Receive user analysis requests from the UI

	Normalize and validate incoming grid values

	Publish analysis jobs to RabbitMQ (user.input routing key)

	Receive asynchronous results from RabbitMQ via background consumers

	Update RESULTS and GRID_SECTIONS caches

	Expose REST endpoints used by the UI to:

	Start new analysis (POST /analyze)

	Poll for completed results (GET /results/{job_id})

	Retrieve sidebar-only updates (GET /grid/{grid}/sections)

	Check service health (GET /health)

Message Flow Overview

	UI sends request → POST /analyze

FastAPI:

	Normalizes the grid

	Generates a job_id

	Publishes a message to RabbitMQ exchange "events" with routing key "user.input"

	Downstream processors pick up the job

	When done, a worker publishes:

	"rag.response" → full analysis

	"ui.sidebar" → sidebar-only update (e.g., weather updates)

	RabbitMQ consumer threads call the appropriate handler:

	on_result → writes to RESULTS[job_id] and also updates GRID_SECTIONS[grid]

	on_sidebar → updates only GRID_SECTIONS[grid]

UI polls:

	/results/{job_id} for finished jobs

	/grid/{grid}/sections every 4s for ongoing sidebar updates

In-Memory Data Stores

RESULTS

	RESULTS: dict[str, dict] = {}

Each entry contains:

	job_id

	grid

	status

	summary

	sections

	updated_at

These objects are final outputs for the main analysis request.

GRID_SECTIONS

GRID_SECTIONS: 

dict[str, dict] = {}

Each entry contains:

	grid sections – dict of panelKey → { data: ... }

	updated_at

These values are updated continuously from RabbitMQ and are intended for the UI sidebar panels.

Message Handlers

on_result(msg)

	Triggered by routing key: rag.response

Responsible for:

	Storing full analysis results under RESULTS[job_id]

	Updating GRID_SECTIONS[grid] with any sections included in the result

Message fields expected:

	job_id

	grid

	summary

	sections (optional)

	timestamp

on_sidebar(msg)

	Triggered by routing key: ui.sidebar

	Used for lightweight sidebar-only updates such as weather, visibility, wind speed, etc.

Responsible for:

	Extracting weather fields into a clean data structure

	Merging into GRID_SECTIONS[grid].sections

	Reflecting updates in any matching RESULTS[job_id] entry if available

	This enables live updates without triggering a full analysis.

REST API Endpoints

GET /health

Returns basic health information, including how many results/grids are currently cached.

POST /analyze

Starts a new analysis job.

Input model:
{
  "grid": "32TKT98765432",
  "query": "What is the piracy risk?"
}
Process:

Grid is normalized

A new job_id is generated

A message is published to RabbitMQ with task="analyze_coords"

Returns:
{
  "job_id": "<uuid>",
  "status": "QUEUED"
}
The client must poll /results/{job_id} to retrieve the final analysis.

GET /results/{job_id}

Returns the completed analysis object from RESULTS[job_id].

If the result is not available yet, returns:
{"detail": "result not ready"}
with HTTP status 404.

GET /grid/{grid}/sections

Returns:
{ "<panelKey>": { "data": { ... } }, ... }
Used by the Web UI for periodic sidebar updates.

Grid is normalized by stripping whitespace and uppercasing.

Grid Normalization

The backend uses a strict normalization function:

	def normalize_grid(grid: str) -> str:
    	return "".join(grid.split()).upper()

Examples:

"32 T KT 9876 5432" → "32TKT98765432"

" 33UUV 12345678 " → "33UUV12345678"

All grid keys in results and sidebar caches are stored in this canonical format.

RabbitMQ Integration

Publisher

The service initializes an Rmq_Publisher on startup, targeting:

host: rmq_broker

exchange: "events"

Used for:

Publishing new analysis jobs (user.input routing key)

Receiver

Rmq_Receiver is configured with:

Handlers:

"rag.response" → on_result

"ui.sidebar" → on_sidebar

Queue bindings:

"results" → "rag.response"

"ui_sidebar" → "ui.sidebar"

The consumer spawns background threads for each queue binding and continuously routes messages to handlers.

Shutdown Behavior

FastAPI intercepts SIGINT and SIGTERM:

Closes publisher

Exits cleanly

Running the FastAPI Service

You can run the service in two different modes:

Mode A — Local Development (Standalone)

Useful for debugging or modifying FastAPI logic.

Requirements:

Python 3.x

RabbitMQ running locally or in Docker

Optional: scrapers, processors, RAG workers (not required for local-only endpoint testing)

local steps:

pip install -r requirements.txt

uvicorn fastapi_server.main:app --host 0.0.0.0 --port 8000 --reload

If running locally without Docker, ensure your RabbitMQ host is reachable via environment variable:

export RMQ_HOST=localhost

Mode B — Full System via Docker Compose (Recommended)

The FastAPI server is part of the project’s full dockerized architecture.

FastAPI appears in the Compose file under:
api_server:
  build:
    context: .
    dockerfile: fastapi_server/Dockerfile
  container_name: fastapi_server
  environment:
    - RMQ_HOST=rmq_broker
  ports:
    - "8000:8000"
  networks:
    - app-network

It participates in the following profiles:

["ui", "full", "uidb", "webdb"]

To bring FastAPI + UI + RMQ + dependencies up:

docker compose --profile full up --build

This starts:

FastAPI server (port 8000)

React UI (port 5173)

RabbitMQ broker

Database and scrapers (depending on profile)

RAG system (if using full profile)

To shut the system down:
docker compose --profile full down ( or replace full with the name of the profile you used)

Extending the FastAPI Service
Adding a new panel type

Modify on_result and/or on_sidebar to include a new section under:
sections = { "new_panel": { "data": {...} } }
FastAPI automatically exposes updated sections through:

/results/{job_id}

/grid/{grid}/sections

The UI will render the new panel once added to its TITLE_MAP.

Adding new request types

Add new routing keys in handlers and queue_bindings

Ensure workers publish messages with matching routing keys

Create your handler function in FastAPI to process and store incoming results

Persistence

Currently, RESULTS and GRID_SECTIONS are in-memory.
If required, these can be replaced with:

Redis

PostgreSQL

MongoDB

Or any durable storage layer

Summary

The FastAPI server acts as the command-and-control hub for DeepSight AI. It:

Accepts analysis requests

Publishes jobs to RabbitMQ

Waits for asynchronous results

Maintains up-to-date sidebar intel

Exposes all data to the Web UI through clean REST routes

Its design keeps it lightweight, stateless, and scalable, while letting RabbitMQ and downstream workers handle the heavy lifting.
