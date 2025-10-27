FROM python:3.12-slim

# Set working directory
WORKDIR /app

COPY shared/ /tmp/shared
RUN pip install /tmp/shared

# Install system dependencies (minimal)
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better Docker layer caching
COPY fastapi_server/requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy only source code
COPY fastapi_server/src/ ./src/

EXPOSE 8000

# fastapi_server/Dockerfile
CMD ["uvicorn", "src.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
