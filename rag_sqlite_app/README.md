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

## Prerequisites / Dependencies

The RAG processor is not a standalone service—it runs inside a larger, multi-container Docker environment.
Before launching the RAG app, ensure the following tools and services are installed and running.
Required Running Services

The RAG service relies on several other containers defined in docker-compose.yml.
Before starting rag-app, make sure these services are already up and healthy:

- RabbitMQ (rmq_broker) — message broker used for all inter-service communication
- Milvus (standalone) — vector database storing embeddings
- Ollama — LLM + embedding model server (reachable via the OLLAMA_HOST URL)


The RAG processor assumes these services are already running in Docker and reachable via the hostnames and ports defined in `docker-compose.yml` (for example, `RMQ_HOST=rmq_broker`, `host=standalone` for Milvus, and the correct `OLLAMA_HOST` URL).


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

## To check log
docker logs -f rag_app-dev

## To check latitude and longitude
docker logs rag_app-dev 2>&1 | Select-String -Pattern "Coordinates estimated|Parsed Geo Est. Grid|Geo Estimate"