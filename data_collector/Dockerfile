FROM mcr.microsoft.com/playwright/python:v1.55.0-noble

WORKDIR /app

COPY shared/ /tmp/shared
RUN pip install /tmp/shared

RUN apt-get update && apt-get install -y \
    gdal-bin \
    libgdal-dev \
    libgeos-dev \
    libproj-dev \
    proj-data \
    proj-bin \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements FIRST (separate from your code)
COPY data_collector/requirements.txt .
RUN pip install --no-cache-dir --ignore-installed numpy -r requirements.txt

# Create directories that will be mounted as volumes
RUN mkdir -p /app/webdata /app/logs

# Copy only source code
COPY data_collector/src/ ./src/

# Create non-root user for security
RUN groupadd -r scraper && useradd -r -g scraper scraper

# Switch to non-root user
RUN chown -R scraper:scraper /app
USER scraper

# Add healthcheck
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import requests; print('healthy')" || exit 1

CMD ["python", "-m", "src.main"]
