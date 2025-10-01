FROM python:3.12-slim

WORKDIR /app

# Install PostgreSQL development headers and compiler
RUN apt-get update && apt-get install -y \
    libpq-dev \
    gcc \
    && rm -rf /var/lib/apt/lists/*
    
# Create non-root user for security
RUN groupadd -r processor && useradd -r -g processor processor

# Copy requirements FIRST (separate from your code)
COPY requirements.txt .
RUN pip install --upgrade pip
RUN pip install --no-cache-dir -r requirements.txt

# Copy only source code
COPY src/ ./src/
COPY Tables.sql .
COPY sampledata.csv . 

RUN chown -R processor:processor /app

# Switch to non-root user
USER processor

CMD ["python", "src/griddataset.py"]