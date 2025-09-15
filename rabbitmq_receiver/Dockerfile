FROM python:3.12-slim

# Set working directory
WORKDIR /app

# Upgrade pip and copy requirements first (for better caching)
RUN pip install --upgrade pip
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy source code
COPY src/ ./src/

# Create data directory if needed
RUN mkdir -p /app/data

# Default command (can be overridden in docker-compose)
CMD ["python", "src/receive.py"]
