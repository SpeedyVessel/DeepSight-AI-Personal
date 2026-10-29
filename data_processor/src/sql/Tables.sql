DROP TABLE IF EXISTS weather_readings CASCADE;
DROP TABLE IF EXISTS wave_readings CASCADE;
--DROP TABLE IF EXISTS cyclone_fix CASCADE;
DROP TABLE IF EXISTS source_hashes CASCADE;
DROP TABLE IF EXISTS piracy_incidents CASCADE;
DROP TABLE IF EXISTS llm_responses CASCADE;
DROP TABLE IF EXISTS request_tracker CASCADE;
DROP TABLE IF EXISTS users CASCADE;
DROP TABLE IF EXISTS locations CASCADE;
DROP TABLE IF EXISTS sources CASCADE;


CREATE TABLE IF NOT EXISTS sources (
    source_id SERIAL PRIMARY KEY,
    url VARCHAR(512) UNIQUE NOT NULL,
    first_seen_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS locations (
    location_id SERIAL PRIMARY KEY,
    grid VARCHAR(50) UNIQUE NOT NULL
);
--New table for users in database, with fields for username, email, password hash, timestamps, and active status.
CREATE TABLE IF NOT EXISTS users (
    user_id SERIAL PRIMARY KEY,
    username VARCHAR(50) UNIQUE NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    is_active BOOLEAN DEFAULT TRUE
    );

CREATE TABLE IF NOT EXISTS source_hashes (
    hash_id SERIAL PRIMARY KEY,
    source_id INT REFERENCES sources(source_id) ON DELETE CASCADE,
    location_id INT REFERENCES locations(location_id) ON DELETE CASCADE,
    current_hash VARCHAR(256) NOT NULL,
    last_updated TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE(source_id, location_id)
);


--CREATE TABLE IF NOT EXISTS cyclone_fix (
--    report_id SERIAL PRIMARY KEY,
--    source_id INT REFERENCES sources(source_id) ON DELETE CASCADE,
--    location_id INT REFERENCES locations(location_id) ON DELETE CASCADE,
--    system_name VARCHAR(255),
--    fix_time VARCHAR(50),
--    dvorak_t_number TEXT,
--    imagery_source TEXT,
--    air_pressure_mb INT,
--    raw_json_data JSONB
--);

CREATE TABLE IF NOT EXISTS weather_readings (
    reading_id SERIAL PRIMARY KEY,
    hash_id INT REFERENCES source_hashes(hash_id) ON DELETE CASCADE,
    source_id INT REFERENCES sources(source_id) ON DELETE CASCADE,
    location_id INT REFERENCES locations(location_id) ON DELETE CASCADE,
    reading_time TIMESTAMP,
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

    CONSTRAINT uq_weather_source_location_time UNIQUE (source_id, location_id, reading_time);

    -- Raw backup
    raw_json_data JSONB
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_weather_source_location_time
ON weather_readings (source_id, location_id, reading_time);

CREATE UNIQUE INDEX IF NOT EXISTS uq_wave_source_location_time
ON wave_readings (source_id, location_id, reading_time);


CREATE TABLE IF NOT EXISTS wave_readings (
    reading_id SERIAL PRIMARY KEY,
    hash_id INT REFERENCES source_hashes(hash_id) ON DELETE CASCADE,
    source_id INT REFERENCES sources(source_id) ON DELETE CASCADE,
    location_id INT REFERENCES locations(location_id) ON DELETE CASCADE,
    reading_time TIMESTAMP,
    wave_height DECIMAL(6,2),
    wave_direction DECIMAL(6,2),
    wave_period DECIMAL(6,2),
    wind_wave_peak_period DECIMAL(6,2),
    wind_wave_height DECIMAL(6,2),
    wind_wave_direction DECIMAL(6,2),
    wind_wave_period DECIMAL(6,2),
    swell_wave_height DECIMAL(6,2),
    swell_wave_direction DECIMAL(6,2),
    swell_wave_period DECIMAL(6,2),
    swell_wave_peak_period DECIMAL(6,2),
    secondary_swell_wave_height DECIMAL(6,2),
    secondary_swell_wave_period DECIMAL(6,2),
    secondary_swell_wave_direction DECIMAL(6,2),
    tertiary_swell_wave_height DECIMAL(6,2),
    tertiary_swell_wave_period DECIMAL(6,2),
    tertiary_swell_wave_direction DECIMAL(6,2),
    sea_surface_temperature DECIMAL(6,2),
    ocean_current_velocity DECIMAL(6,2),
    ocean_current_direction DECIMAL(6,2),
    sea_level_height_msl DECIMAL(6,2),
    CONSTRAINT uq_wave_source_location_time UNIQUE (source_id, location_id, reading_time),
    raw_json_data JSONB,
    created_at TIMESTAMP DEFAULT NOW()
);

-- piracy data source URLs and hashes will saved in SOURCES and SOURCE_HASHES tables
-- this table just stores specifics about each piracy incident
-- maybe later create separate tables for piracy sources and source_hashes
CREATE TABLE IF NOT EXISTS piracy_incidents (
    incident_id VARCHAR(40) PRIMARY KEY,
    hash_id INT NOT NULL REFERENCES source_hashes(hash_id) ON DELETE CASCADE,
    source_id INT NOT NULL REFERENCES sources(source_id) ON DELETE CASCADE,
    location_id INT NOT NULL REFERENCES locations(location_id) ON DELETE CASCADE,
    incident_date TIMESTAMPTZ NOT NULL, -- date of incident
    report_date TIMESTAMPTZ, -- date incident was reported
    latitude DECIMAL(7, 4) CHECK (latitude BETWEEN -90 AND 90),
    longitude DECIMAL(7,4) CHECK (longitude BETWEEN -180 AND 180),
    attack_type TEXT, -- ex. boarding, hijacking, suspicious approach
    vessel_type TEXT, -- ex. cargo, tanker, yacht
    vessel_name TEXT, -- target vessel name
    threat_level TEXT DEFAULT 'None', -- determined by LLM
    violence_level TEXT DEFAULT 'None', -- determined by LLM
    deaths INT DEFAULT 0,
    injuries INT DEFAULT 0,
    description TEXT NOT NULL, -- description of incident
    parser_confidence float DEFAULT 0.0, -- determined by LLM
    parsed_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS llm_responses(
    id SERIAL PRIMARY KEY,
    mgrs_filter VARCHAR(50),
    user_prompt TEXT,
    llm_answer TEXT,
    request_id TEXT,
    received_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS request_tracker (
    request_id UUID PRIMARY KEY, -- unique ID for each user request, shared across all handlers
    user_id INT REFERENCES users(user_id) ON DELETE CASCADE,
    grid VARCHAR(50) REFERENCES locations(grid) ON DELETE CASCADE,
    prompt TEXT,

-- For select_tools (see data.py) function to operate:
-- weather_required BOOLEAN DEFAULT FALSE,
-- wave_required BOOLEAN DEFAULT FALSE,

    weather_done BOOLEAN DEFAULT FALSE,
    wave_done BOOLEAN DEFAULT FALSE,
    --source_type VARCHAR(50),
    status VARCHAR(50) DEFAULT 'pending',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW(),
    completed_at TIMESTAMPTZ

);
