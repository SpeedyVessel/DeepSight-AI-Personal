-- Table to store the unique URLs of data sources.
CREATE TABLE IF NOT EXISTS sources (
    source_id SERIAL PRIMARY KEY,
    url VARCHAR(512) UNIQUE NOT NULL,
    first_seen_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS source_hashes (
    hash_id SERIAL PRIMARY KEY,
    source_id INT REFERENCES sources(source_id) ON DELETE CASCADE,
    location_id INT REFERENCES locations(location_id) ON DELETE CASCADE,
    current_hash VARCHAR(256) NOT NULL,
    last_updated TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(source_id, location_id)  -- One hash per source+location combo
);

-- Table for storm reports
CREATE TABLE IF NOT EXISTS cyclone_fix (
    report_id SERIAL PRIMARY KEY,
    source_id INT REFERENCES sources(source_id) ON DELETE CASCADE,
    location_id INT REFERENCES locations(location_id) ON DELETE CASCADE,
    system_name VARCHAR(255),
    fix_time VARCHAR(50),
    latitude DECIMAL(9, 6),
    longitude DECIMAL(9, 6),
    mgrs_grid VARCHAR(50),
    dvorak_t_number TEXT,
    imagery_source TEXT,
    air_pressure_mb INT, 
    raw_json_data JSONB
);

CREATE TABLE IF NOT EXISTS locations (
    location_id SERIAL PRIMARY KEY,
    latitude DECIMAL(9,6) NOT NULL,
    longitude DECIMAL(9,6) NOT NULL,
    mgrs_grid VARCHAR(50),
    UNIQUE(latitude, longitude)  
);

CREATE TABLE IF NOT EXISTS weather_readings (
    reading_id SERIAL PRIMARY KEY,
    hash_id INT REFERENCES source_hashes(hash_id) ON DELETE CASCADE,
    location_id INT REFERENCES locations(location_id) ON DELETE CASCADE,

    -- Time for each hourly record
    reading_time TIMESTAMP,

    -- Variables from scraped_data_meteo.json
    temperature_2m DECIMAL(5,2),
    apparent_temperature DECIMAL(5,2),
    precipitation_probability DECIMAL(5,2),
    precipitation DECIMAL(5,2),
    pressure_msl DECIMAL(7,2),
    surface_pressure DECIMAL(7,2),
    visibility DECIMAL(10,2),
    wind_speed_10m DECIMAL(6,2),
    wind_speed_80m DECIMAL(6,2),
    wind_speed_120m DECIMAL(6,2),
    wind_speed_180m DECIMAL(6,2),
    wind_direction_10m DECIMAL(5,2),
    wind_direction_80m DECIMAL(5,2),
    wind_direction_120m DECIMAL(5,2),
    wind_direction_180m DECIMAL(5,2),
    wind_gusts_10m DECIMAL(6,2),

    -- Raw backup
    raw_json_data JSONB
);

CREATE TABLE IF NOT EXISTS llm_responses(
    -- prompt_id SERIAL PRIMARY KEY,
    id SERIAL PRIMARY KEY,
    -- grid_query VARCHAR(50),
    mgrs_filter VARCHAR(50),
    -- prompt_text TEXT,
    user_prompt TEXT,
    -- status VARCHAR(50) DEFAULT 'pending',
    llm_answer TEXT,
    received_at TIMESTAMPTZ DEFAULT NOW()
    -- llm_response TEXT

);

/*
-- Table for maritime piracy incidents.
CREATE TABLE IF NOT EXISTS piracy_incidents (
incident_id SERIAL PRIMARY KEY,
hash_id INT REFERENCES source_hashes(hash_id) ON DELETE CASCADE,
incident_time TIMESTAMPTZ,
latitude DECIMAL(9, 6),
longitude DECIMAL(9, 6),
mgrs_grid VARCHAR(50),
vessel_type VARCHAR(255),
incident_description TEXT,
raw_json_data JSONB
);

-- To store the generated summaries from the LLM
CREATE TABLE IF NOT EXISTS llm_summaries (
summary_id SERIAL PRIMARY KEY,
-- hash_id can be NULL here because a summary might be generated from multiple sources, not just one file.
hash_id INT REFERENCES source_hashes(hash_id) ON DELETE SET NULL,
mgrs_grid VARCHAR(50),
summary_text TEXT,
created_at TIMESTAMPTZ DEFAULT NOW()
);
*/