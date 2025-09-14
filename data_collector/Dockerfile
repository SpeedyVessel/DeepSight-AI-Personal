FROM python:3.12-slim

# Install system dependencies for web scraping
RUN apt-get update && apt-get install -y \
    curl \
    wget \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Create non-root user for security
RUN groupadd -r scraper && useradd -r -g scraper scraper
RUN chown -R scraper:scraper /app

# Copy requirements FIRST (separate from your code)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy only source code
COPY src/ ./src/

# Switch to non-root user
USER scraper

# Add healthcheck
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import requests; print('healthy')" || exit 1

CMD ["python", "src/webscraper.py"]
