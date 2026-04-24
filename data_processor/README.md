# Data Processor Service

## Overview
  - The Data Processor is a core backend service responsible for managing marine data collection, storage, and retrieval.
  - It acts as the central link between the UI, scrapers, RabbitMQ, PostgreSQL, and the RAG system.
  - This service ensures that every user request for an MGRS grid is fulfilled, either immediately from the database or by triggering the scrapers to collect fresh data when necessary.
  - Previous teams included blocks of code for handling cyclone data, but as of May 2026, it is not used.
    - We have left cyclone code in the files (`db_access.py` and `Tables.sql`), but commented it out in case future teams want to use it.

## This service manages:
  - UI request
  - Database lookups and inserts
  - Scraper handling
  - Hash tracking
  - Dataset building for the RAG system
  - UI Sidebar data
  - LLM response handling
## Core 1 - Data Management & Orchestration
  ### Focuses on everything related to data itself: how it's collected, stored, updated, and reused
  - Handle incoming UI grid requests
  - Inserts or finds 'location_id' for each grid
  - Check if a grid already has weather or wave data
  - Trigger weather/wave scrapers when data is missing (piracy scrapers are scheduled to run every 24 hours)
  - Store all returned weather/wave data 
  - Maintain hashes to detect when source changes
  - Build structured datasets for the RAG component
  - Publish sidebar data to the UI
  - Stores LLM outputs for reference
## Core 2 - Request Flow & System Routing
  ### Core 2 is the “flow controller” of the platform. It determines *when* to scrape, *when* to reuse data, and *when* to passresults to the LLM.
  - UI Request -> Data Processor
    - The UI sends a request with { grid, query, request_id }.
    - The processor checks whether the grid already exists in weather_readings, wave_readings, or piracy_incidents.
      - If data exists → go directly to RAG
      - If missing → trigger weather/wave scrapers
    - Creates an entry in `request_tracker` so the system know when both weather and wave data return
    - When both scrapers finish
      - Store readings in the database
      - Build the combined dataset
      - Send dataset to RAG
      - Return the final summary back to the UI
## High-Level Flow
  - UI sends a grid request  
  - Data Processor checks for existing readings  
  - If found → skip scraping and process immediately  
  - If missing → trigger weather/wave scrapers  
  - Store incoming data and update request status  
  - Build dataset and send to RAG  
  - Store LLM response and return it to UI
## Message Queues
- `user.input` → UI requests  
- `newdata.weather` → Weather scraper output  
- `newdata.wave` → Wave scraper output  
- `piracy.parsed` → Piracy scraper output
- `hash.store` → Store new source hashes  
- `hash.request` → Retrieve stored hashes  
- `rag.response` → RAG → Data Processor responses  
## Database Overview
  Tables managed by the Data Processor include:
  - `sources`  -> Stores the soure URLs used by the scrapers (each URL = one data source)
  - `locations`  -> Stores each unique MGRS grid requested by the system
  - `source_hashes` -> Tracks the latest hash for each (source_id, location_id) pair so the system can detect when upstream datachanges.
  - `weather_readings`  -> Stores weather data returned by weather API for a specific grid
  - `wave_readings`  -> Stores wave data returned by Wave API for a specific grid
  - `piracy_incidents` → Stores piracy incident data returned by piracy scrapers for a specific grid
  - `cyclone_fix`  -> Stores cyclone data, for when cyclone data is available
  - `llm_responses`  -> Stores the final LLM summary sent back to the UI for that request
  - `request_tracker` -> Tracks each UI request until both scrapers (weather + wave) complete.

  The full schema is stored in `src/sql/Tables.sql`.

## Setting Up the .env file (Required)
  - The Data Processor requires a `.env` file for connecting to the PostgreSQL database. This file is not tracked by Git, so it will not be present when the repo is cloned.
  - The `.env` file in the workflow must include the following
    - DB_NAME=deepsightai_db
    - DB_USER=postgres
    - DB_PASSWORD=547
    - DB_HOST=postgres
    - DB_PORT=5432
    ### Note: 
      - The service will not start without these values
      - Each developer must create their own `.env` file manually after cloning the repo.
      - The `.env` file sits at the project root. The data processor loads it automatically at runtime.
    
## Docker Commands
  ### 1. To build only the data_processor container
  - run `docker-compose --profile db build`
    - This db Profile includes data_processor service.
    - This command builds the container using data_processor/Dockerfile.
    - Any change to the Python files requires rebuilding
  
  ### 2. To bring the data_processor container up
  - run `docker-compose --profile db up`
    - Starts data_processor, postgres, and rmq_broker (since they are dependencies)
    - Useful for debugging data_processor only

  ### 3: To build the full system
  - run `docker-compose --profile full build`
  
  ### 4. To bring up the full system
  - run `docker-compose --profile full up -d`
    - Starts everything: UI, API server, scrapers, data processor, RAG, Milvus, etc.
    - Useful for integration testing or full-pipeline testing
    - The -d option prevents logging from appearing in your terminal. You can view logs in Docker Desktop.
  
  ### 5. To build Data Processor with Webscraper and UI 
  - run `docker-compose --profile webdb build`
    - Used to build Data Processor together with UI, API, Webscraper, DB, and RMQ
  
  ### 6. To bring the webscraper profile up
  - run `docker-compose --profile webdb up`
    - Used to bring up the full scraper + UI + API + database setup along with the Data Processor.
  
  ### 7. Clean unused containers, images
  - run `docker system prune`
    - When working with many containers (UI, scrapers, DB, RAG, etc.), Docker can accumulate unused resources that may cause conflicts  or stale behaviors. The prune commands help keep your environment clean.

## File Locations
  - data_processor/src/data.py → Main service logic and message handlers  
  - data_processor/src/db_access.py → All database operations  
  - src/sql/Tables.sql → Full PostgreSQL schema  
  - data_processor/Dockerfile → Build file for this service  
  - .env (project root) → Required database credentials  

