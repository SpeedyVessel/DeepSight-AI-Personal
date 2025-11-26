# Data Processor Service

## Overview
  - The Data Processor is a core backend service responsible for managing marine data collection, storage, and retrieval. It acts as the central link between the UI, scrapers, RabbitMQ, PostgreSQL, and the RAG system.
  - This service ensures that every user request for an MGRS grid is fulfilled, either immediately from the database or by triggering the scrapers to collect fresh data when necessary.

  ## This service manages:
    - UI request
    - Database lookups and inserts
    - Scraper handling
    - Hash tracking
    - Dataset building for the RAG system
    - UI Sidebar data
    - LLM response handling


  ### Core 1
    - Handle incoming UI grid requests
    - Check if a grid already has weather or wave data
    - Trigger scrapers when data is missing
    - Store all returned weather/wave data 
    - Maintain hashes to detect when source change
    - Build datasets for the RAG component

  ### Core 2
    - UI Request -> Data Processor
      - The UI sends a request with { grid, query, request_id }.
      - The processor checks whether the grid already exists in weather_readings or wave_readings.
        - If data exists → go directly to RAG
        - If missing → trigger scrapers

