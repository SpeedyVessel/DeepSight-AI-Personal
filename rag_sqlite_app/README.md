## Weather & Sea-State Retrieval-Augmented Generation System
This service implements a Retrieval-Augmented Generation (RAG) pipeline for the DeepSight AI application.
It processes weather/sea-state data for MGRS grid locations, stores structured data in Milvus, and generates intelligent summaries through Ollama + Mistral, all fully containerized with Docker Compose.

## Features
- Milvus Vector Database for fast similarity search
- Ollama (Mistral) for on-device LLM inference
- RabbitMQ-driven event architecture
- Grid-filtered retrieval (mgrs==“12SWD1234”)
- Deterministic weather-only LLM responses
- Source URLs included in the final answer
- Cold-start warmup for Milvus, embeddings, and LLM
- Idempotent indexing with safe-updates
- Fully isolated via Docker Compose

## Run Locally:
### Prerequisites:
- Python 3.12+ installed
- VS Code with Python extension
- Git 
- Navigate to module root: `cd path\to\deepsight_ai\rag_sqlite_app`

## Run in Docker
## Prerequisites:
- Docker Desktop installed and running
- Navigate to project root: `cd path/to/deepsight_ai`

## Pull the Mistral model
docker exec ollama ollama pull mistral

## Launch everything
docker compose --profile full up --build

## Launch RAG only
docker compose --profile rag up --build