-- DROP TABLE IF EXISTS cyclone_fixes;
-- DROP TABLE IF EXISTS source_hashes;
-- DROP TABLE IF EXISTS sources;

CREATE TABLE IF NOT EXISTS sources (
    source_id SERIAL PRIMARY KEY,
    url VARCHAR(512) UNIQUE NOT NULL,
    first_seen_at TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS source_hashes (
    hash_id SERIAL PRIMARY KEY,
    source_id INT REFERENCES sources(source_id) ON DELETE CASCADE,
    content_hash VARCHAR(256) NOT NULL,
    scraped_at TIMESTAMPTZ NOT NULL, -- Timestamp from the manifest file
    processed_at TIMESTAMPTZ DEFAULT NOW(), -- Timestamp from when this script runs
    UNIQUE(source_id, content_hash) -- Ensure we don't store the same hash twice for the same source
);

CREATE TABLE IF NOT EXISTS cyclone_fixes (
    fix_id SERIAL PRIMARY KEY,
    hash_id INT REFERENCES source_hashes(hash_id) ON DELETE CASCADE, -- Links to a specific version of a file
    system_name VARCHAR(255),
    fix_time VARCHAR(50),
    latitude DECIMAL(9, 6),
    longitude DECIMAL(9, 6),
    mgrs_grid VARCHAR(50),
    dvorak_t_number VARCHAR(50),
    imagery_source VARCHAR(100),
    raw_json_data JSONB -- Store the original JSON for future-proofing
);
