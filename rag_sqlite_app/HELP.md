# Start Ollama service first
docker compose --profile llm up -d

# Pull the Mistral model
docker exec ollama ollama pull mistral

# Create directories
mkdir -p ./volumes/rag_data

# Initialize database
docker compose --profile rag-setup run --rm rag-setup

# Development mode with hot reload
docker compose --profile rag -f docker-compose.yml -f docker-compose.dev.yml up

# Production mode
docker compose --profile rag up

# Test standalone LangChain integration
docker compose --profile llm-test -f docker-compose.yml -f docker-compose.dev.yml run --rm llm-test
