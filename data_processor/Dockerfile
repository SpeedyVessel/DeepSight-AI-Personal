FROM python:3.12-slim

WORKDIR /app

COPY shared/ /tmp/shared
RUN pip install /tmp/shared

# Install PostgreSQL development headers and compiler
RUN apt-get update && apt-get install -y \
    libpq-dev \
    gcc \
    && rm -rf /var/lib/apt/lists/*
    
# Create non-root user for security
RUN groupadd -r processor && useradd -r -g processor processor

# Copy requirements FIRST (separate from your code)
COPY data_processor/requirements.txt .
RUN pip install --upgrade pip
RUN pip install --no-cache-dir -r requirements.txt

# Copy only source code
COPY data_processor/src/ ./src/
COPY data_processor/Tables.sql .
# COPY sampledata.csv . 
# COPY hash_data.json .                
# COPY scraped_data/ ./scraped_data/

RUN chown -R processor:processor /app

# Switch to non-root user
USER processor

CMD ["python", "-u", "src/data.py"]