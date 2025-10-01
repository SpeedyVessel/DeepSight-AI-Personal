-- Drop tables in the correct order to avoid dependency errors
DROP TABLE IF EXISTS weather_readings;
DROP TABLE IF EXISTS stations;
DROP TABLE IF EXISTS dates;
-- DROP TABLE IF EXISTS sources;

-- Table to store unique data sources 
/*
CREATE TABLE sources (
    source_id SERIAL PRIMARY KEY,
    source_name VARCHAR(255) UNIQUE NOT NULL
);
*/
-- Table to store unique date information
CREATE TABLE dates (
    date_id SERIAL PRIMARY KEY,
    full_date DATE UNIQUE NOT NULL,
    year INT,
    month INT,
    week_of_year INT
);

-- Table to store unique weather station information
CREATE TABLE stations (
    station_id SERIAL PRIMARY KEY,
    station_code VARCHAR(50) UNIQUE NOT NULL,
    city VARCHAR(255),
    state VARCHAR(255),
    location_coordinates VARCHAR(255),
    latitude DECIMAL (9, 6),
    longitude DECIMAL (9, 6),
    grid_coordinates VARCHAR(50)
);

-- Central table to store the actual weather measurements
CREATE TABLE weather_readings (
    reading_id SERIAL PRIMARY KEY,
    -- Foreign keys linking to the other tables
    date_id INT REFERENCES dates(date_id),
    station_id INT REFERENCES stations(station_id),
    -- source_id INT REFERENCES sources(source_id), -- Link to the new sources table
    
    -- Weather measurements
    precipitation DECIMAL(10, 2),
    avg_temp DECIMAL(5, 2),
    max_temp DECIMAL(5, 2),
    min_temp DECIMAL(5, 2),
    wind_direction INT,
    wind_speed DECIMAL(5, 2),
    observation_timestamp TIMESTAMPTZ -- Column for the new timestamp
);

/*
-- Drop tables if they exist to start fresh
DROP TABLE IF EXISTS retrieved_data;
DROP TABLE IF EXISTS sources;
DROP TABLE IF EXISTS locations;

-- Table to store the sources of information
CREATE TABLE sources (
    source_id SERIAL PRIMARY KEY,
    url VARCHAR(255) NOT NULL UNIQUE,
    data_source_type VARCHAR(50),
    description TEXT
);

-- Table to store specific locations
CREATE TABLE locations (
    location_id SERIAL PRIMARY KEY,
    grid_coordinates VARCHAR(100) NOT NULL UNIQUE
);

-- Table to hold data and link everything together
CREATE TABLE retrieved_data (
    data_id SERIAL PRIMARY KEY,
    -- This links each piece of data to a row in the 'sources' table
    source_id INT REFERENCES sources(source_id),
    -- This links each piece of data to a row in the 'locations' table
    location_id INT REFERENCES locations(location_id),
    -- This is where the actual text from the website will be stored
    raw_text TEXT NOT NULL,
    retrieved_at TIMESTAMPTZ DEFAULT NOW(),
    data_type VARCHAR(50)
);
*/
