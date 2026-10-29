import os, threading, sys, logging
from decimal import Decimal
import json
import psycopg2
from datetime import datetime, timezone
from dotenv import load_dotenv, find_dotenv
import random


# Load .env from repo root even when running from /src
load_dotenv(find_dotenv())
load_dotenv('data_processor/.env')

def _coerce_timestamptz(value, field_name, allow_none=False):
    """AI-Generated: Validate application timestamps before they reach Postgres."""
    if value in (None, ""):
        if allow_none:
            return None
        raise ValueError(f"{field_name} is required")

    if isinstance(value, datetime):
        dt = value
    elif isinstance(value, str):
        candidate = value.strip()
        if not candidate:
            if allow_none:
                return None
            raise ValueError(f"{field_name} is required")

        if candidate.endswith("Z"):
            candidate = f"{candidate[:-1]}+00:00"

        try:
            dt = datetime.fromisoformat(candidate)
        except ValueError as exc:
            raise ValueError(f"Invalid {field_name}: {value!r}") from exc
    else:
        raise ValueError(f"Invalid {field_name} type: {type(value).__name__}")

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)

    return dt.astimezone(timezone.utc)

class DB_Access:
    def __init__(self):
        self.logger = logging.getLogger("Data_Processor")
        # --------------- Thread Locks ------------------
        # Used to protect critical DB operations from running at the same 
        # time across multiple threads. Prevents race conditions under heavy load. 
        self.db_connection_lock = threading.Lock()
        self.pending_request_lock = threading.Lock()
    
# ------------------------------------------------- DB Connection Helper ----------------------------------------------------- #    
    def get_db_connection(self):
    # Establishes and returns a database connection using .env variables.
        return psycopg2.connect(
            dbname=os.getenv("DB_NAME"), user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"), host=os.getenv("DB_HOST"), port=os.getenv("DB_PORT")
        )
    
   
    def verify_database_schema(self):
        """Check that required tables exist without modifying data."""

        required_tables = [
            "sources",
            "locations",
            "source_hashes",
            "weather_readings",
            "wave_readings",
            "piracy_incidents",
            "request_tracker",
            "llm_responses"
        ]

        conn = self.get_db_connection()

        try:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT table_name
                    FROM information_schema.tables
                    WHERE table_schema = 'public'
                      AND table_name = ANY(%s);
                """, (required_tables,))

                existing_tables = {
                    row[0] for row in cur.fetchall()
                }

                missing_tables = (
                    set(required_tables) - existing_tables
                )

                if missing_tables:
                    raise RuntimeError(
                        f"Missing database tables: {missing_tables}"
                    )

                
                cur.execute("""
                    CREATE UNIQUE INDEX IF NOT EXISTS
                        uq_weather_source_location_time
                    ON weather_readings (
                        source_id,
                        location_id,
                        reading_time
                    );
                """)

                
                cur.execute("""
                    CREATE UNIQUE INDEX IF NOT EXISTS
                        uq_wave_source_location_time
                    ON wave_readings (
                        source_id,
                        location_id,
                        reading_time
                    );
                """)

                conn.commit()

                self.logger.info(
                    "Database schema verification successful."
                )
                return True

        finally:
            conn.close()


 # ------------------------------------------------- DB CRUD Helper Methods ------------------------------------------ #

# -- Insert / Upsert Helpers --

    def insert_data_source(self, url):
        """Insert a new source or update existing one"""
        with self.db_connection_lock:
            conn = self.get_db_connection()
            cur = conn.cursor()
            source_id = None
            try: 
                cur.execute('''
                    INSERT INTO sources (url)
                    VALUES (%s)
                    ON CONFLICT (url) DO UPDATE SET URL = EXCLUDED.URL
                    RETURNING source_id;
                    ''', (url,))
                source_id = cur.fetchone()[0]
                conn.commit()
            except Exception as e:
                self.logger.warning(f'Database failed to insert {url}. \n{e}')
                conn.rollback()
                raise
            finally:
                cur.close()
                conn.close()
        return source_id

    def insert_location(self, grid):
        """Insert a new location or update an existing one"""
        with self.db_connection_lock:
            conn = self.get_db_connection()
            cur = conn.cursor()
            location_id = None
            try: 
                cur.execute('''
                    INSERT INTO locations (grid)
                    VALUES (%s)
                    ON CONFLICT (grid) DO UPDATE SET grid = EXCLUDED.grid
                    RETURNING location_id;
                    ''', (grid,))
                location_id = cur.fetchone()[0]
                conn.commit()
            except Exception as e:
                self.logger.warning(f'Database failed to insert {grid}. \n{e}')
                conn.rollback()
                raise
            finally:
                cur.close()
                conn.close()
        return location_id

    def insert_or_updated_hash(self, source_id, location_id, new_hash):
        """Insert or update hash for a source+location combination"""
        with self.db_connection_lock:
            conn = self.get_db_connection()
            cur = conn.cursor()
            hash_id = None
            try: 
                cur.execute('''
                    INSERT INTO source_hashes (source_id, location_id, current_hash, last_updated)
                    VALUES (%s, %s, %s, NOW())
                    ON CONFLICT (source_id, location_id) DO UPDATE SET current_hash = EXCLUDED.current_hash, last_updated = NOW()
                    RETURNING hash_id;
                    ''', (source_id, location_id, new_hash))
                hash_id = cur.fetchone()[0]
                conn.commit()
            except Exception as e:
                self.logger.warning(f'Database failed to insert {new_hash}. \n{e}')
                conn.rollback()
                raise
            finally:
                cur.close()
                conn.close()
        return hash_id

    # -- Handles both existing and new hash records without overwriting existing hashes. --
    
    def get_or_create_piracy_hash_id(
        self, source_id, location_id
    ):
        """Find or create a piracy source/location reference."""

        with self.db_connection_lock:
            conn = self.get_db_connection()

            try:
                with conn:
                    with conn.cursor() as cur:
                        cur.execute("""
                            INSERT INTO source_hashes
                                (source_id, location_id, current_hash)
                            VALUES (%s, %s, '')
                            ON CONFLICT (source_id, location_id)
                            DO NOTHING
                            RETURNING hash_id;
                        """, (source_id, location_id))

                        row = cur.fetchone()

                        if row is None:
                            cur.execute("""
                                SELECT hash_id
                                FROM source_hashes
                                WHERE source_id = %s
                                  AND location_id = %s;
                            """, (source_id, location_id))

                            row = cur.fetchone()

                        if row is None:
                            raise RuntimeError(
                                "Could not retrieve piracy hash ID"
                            )

                        return row[0]

            finally:
                conn.close()



    # def insert_cyclone_data(self, hash_id, new_data, grid):
    #     """Insert cyclone fix record if data exists"""
    #     with self.db_connection_lock:
    #         conn = self.get_db_connection()
    #         cur = conn.cursor()
    #         try:
    #             if new_data:
    #                 print("Inserting cyclone data...")
    #                 cur.execute("""
    #                     INSERT INTO cyclone_fix
    #                     (hash_id, system_name, fix_time, grid, dvorak_t_number, imagery_source, raw_json_data)
    #                     VALUES (%s, %s, %s, %s, %s, %s, %s); """,
    #                     (
    #                         hash_id, new_data.get('system'), new_data.get('fix_time'), grid,
    #                         new_data.get('dvorak'), new_data.get('source'), json.dumps(new_data, default=str)
    #                     ))
    #                 print(f"Cyclone data stored for system: {new_data.get('system')}")
    #             else:
    #                 print("Cyclone data doesn't exist.")
    #         except Exception as e:
    #             self.logger.warning(f"Failed to insert cyclone data: {e}")
    #             conn.rollback()
    #         finally:
    #             cur.close()
    #             conn.close()

    def insert_weather_data(self, source_id, location_id, hash_id, message_data):
        """
        Insert weather readings from array data.
        Each array index represents one hour of weather data.
        """
        with self.db_connection_lock:
            conn = self.get_db_connection()
            cur = conn.cursor()
            try:
                # Get all the arrays
                timestamps = message_data.get("date", [])
                temps = message_data.get("temperature_2m", [])
                apparent_temps = message_data.get("apparent_temperature", [])
                precip_prob = message_data.get("precipitation_probability", [])
                precip = message_data.get("precipitation", [])
                pressure_msl = message_data.get("pressure_msl", [])
                surface_pressure = message_data.get("surface_pressure", [])
                visibility = message_data.get("visibility", [])
                wind_speed_10m = message_data.get("wind_speed_10m", [])
                wind_speed_80m = message_data.get("wind_speed_80m", [])
                wind_speed_120m = message_data.get("wind_speed_120m", [])
                wind_speed_180m = message_data.get("wind_speed_180m", [])
                wind_dir_10m = message_data.get("wind_direction_10m", [])
                wind_dir_80m = message_data.get("wind_direction_80m", [])
                wind_dir_120m = message_data.get("wind_direction_120m", [])
                wind_dir_180m = message_data.get("wind_direction_180m", [])
                wind_gusts_10m = message_data.get("wind_gusts_10m", []) 

                # Determine number of records (use longest array)
                num_records = len(timestamps) #Each weather reading must have a timestamp. 
                #Use timestamps as the main array to determine the number of records to insert. If timestamps is empty, then no weather readings are available.
                if num_records == 0:
                    self.logger.warning("No weather data arrays found in message")
                    return

                self.logger.info(f"Inserting {num_records} weather readings")


                # Insert each hourly reading
                for i in range(num_records):
                    reading_time = (_coerce_timestamptz(timestamps[i], "reading_time")) #Changed so keep reading_time from being NULL.
                    cur.execute("""
                        INSERT INTO weather_readings (
                            source_id, location_id, hash_id, reading_time,
                            temperature_2m, apparent_temperature, precipitation_probability,
                            precipitation, pressure_msl, surface_pressure, visibility,
                            wind_speed_10m, wind_speed_80m, wind_speed_120m, wind_speed_180m,
                            wind_direction_10m, wind_direction_80m, wind_direction_120m, wind_direction_180m,
                            wind_gusts_10m
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (source_id, location_id, reading_time)
                        DO NOTHING
                    """, (
                        source_id,
                        location_id,
                        hash_id,
                        reading_time,
                        temps[i] if i < len(temps) else None,
                        apparent_temps[i] if i < len(apparent_temps) else None,
                        precip_prob[i] if i < len(precip_prob) else None,
                        precip[i] if i < len(precip) else None,
                        pressure_msl[i] if i < len(pressure_msl) else None,
                        surface_pressure[i] if i < len(surface_pressure) else None,
                        visibility[i] if i < len(visibility) else None,
                        wind_speed_10m[i] if i < len(wind_speed_10m) else None,
                        wind_speed_80m[i] if i < len(wind_speed_80m) else None,
                        wind_speed_120m[i] if i < len(wind_speed_120m) else None,
                        wind_speed_180m[i] if i < len(wind_speed_180m) else None,
                        wind_dir_10m[i] if i < len(wind_dir_10m) else None,
                        wind_dir_80m[i] if i < len(wind_dir_80m) else None,
                        wind_dir_120m[i] if i < len(wind_dir_120m) else None,
                        wind_dir_180m[i] if i < len(wind_dir_180m) else None,
                        wind_gusts_10m[i] if i < len(wind_gusts_10m) else None
                    ))
                conn.commit()
                self.logger.info(f"Successfully inserted {num_records} weather readings")

            except Exception as e:
                self.logger.error(f"Failed to insert weather data: {e}")
                import traceback
                traceback.print_exc()
                raise
            finally:
                cur.close()
                conn.close()

    def insert_wave_data(self, source_id, location_id, hash_id, message_data):
        """
        Insert wave readings into the database
        """
        with self.db_connection_lock:
            conn = self.get_db_connection()
            cur = conn.cursor()
            try:
                self.logger.info("Insert wave data")

                wave_height = self.get_value_safely("wave_height", message_data)
                wave_direction = self.get_value_safely("wave_direction", message_data)
                wave_period = self.get_value_safely("wave_period", message_data)
                wind_wave_peak_period = self.get_value_safely("wind_wave_peak_period", message_data)
                wind_wave_height = self.get_value_safely("wind_wave_height", message_data)
                wind_wave_direction = self.get_value_safely("wind_wave_direction", message_data)
                wind_wave_period = self.get_value_safely("wind_wave_period", message_data)
                swell_wave_height = self.get_value_safely("swell_wave_height", message_data)
                swell_wave_direction = self.get_value_safely("swell_wave_direction", message_data)
                swell_wave_period = self.get_value_safely("swell_wave_period", message_data)
                swell_wave_peak_period = self.get_value_safely("swell_wave_peak_period", message_data)
                secondary_swell_wave_height = self.get_value_safely("secondary_swell_wave_height", message_data)
                secondary_swell_wave_period = self.get_value_safely("secondary_swell_wave_period", message_data)
                secondary_swell_wave_direction = self.get_value_safely("secondary_swell_wave_direction", message_data)
                tertiary_swell_wave_height = self.get_value_safely("tertiary_swell_wave_height", message_data)
                tertiary_swell_wave_period = self.get_value_safely("tertiary_swell_wave_period", message_data)
                tertiary_swell_wave_direction = self.get_value_safely("tertiary_swell_wave_direction", message_data)
                sea_surface_temperature = self.get_value_safely("sea_surface_temperature", message_data)
                ocean_current_velocity = self.get_value_safely("ocean_current_velocity", message_data)
                ocean_current_direction = self.get_value_safely("ocean_current_direction", message_data)
                sea_level_height_msl = self.get_value_safely("sea_level_height_msl", message_data)
    
                if all(v is None for v in [
                    wave_height, wave_direction, wave_period,
                    wind_wave_height, swell_wave_height,
                    sea_surface_temperature, ocean_current_velocity
                ]):
                    self.logger.info(message_data)
                    self.logger.warning("No valid wave data found in message — skipping insert.")
                    #Return False when no valid wave data is available so the caller knows not to mark pending request as complete
                    return False

                self.logger.info("Valid wave data found, proceeding with insert.")

                reading_time = _coerce_timestamptz(message_data.get("date"), "reading_time")

                cur.execute("""
                    INSERT INTO wave_readings (
                        source_id, hash_id, location_id, reading_time,
                        wave_height, wave_direction, wave_period,
                        wind_wave_peak_period, wind_wave_height, wind_wave_direction, wind_wave_period,
                        swell_wave_height, swell_wave_direction, swell_wave_period, swell_wave_peak_period,
                        secondary_swell_wave_height, secondary_swell_wave_period, secondary_swell_wave_direction,
                        tertiary_swell_wave_height, tertiary_swell_wave_period, tertiary_swell_wave_direction,
                        sea_surface_temperature, ocean_current_velocity, ocean_current_direction,
                        sea_level_height_msl
                    ) VALUES ( %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (source_id, location_id, reading_time)
                    DO NOTHING
                """, (
                    source_id,
                    hash_id,
                    location_id,
                    reading_time,
                    wave_height, wave_direction, wave_period,
                    wind_wave_peak_period, wind_wave_height, wind_wave_direction, wind_wave_period,
                    swell_wave_height, swell_wave_direction, swell_wave_period, swell_wave_peak_period,
                    secondary_swell_wave_height, secondary_swell_wave_period, secondary_swell_wave_direction,
                    tertiary_swell_wave_height, tertiary_swell_wave_period, tertiary_swell_wave_direction,
                    sea_surface_temperature, ocean_current_velocity, ocean_current_direction,
                    sea_level_height_msl
                ))
                conn.commit()
                num_records = cur.rowcount
                self.logger.info(f"Succesfully inserted {num_records} wave readings")
                return True

            except Exception as e:
                self.logger.error(f"Failed to insert wave data: {e}")
                import traceback
                traceback.print_exc()
                raise
            finally:
                cur.close()
                conn.close()

    def insert_piracy_data(self, source_id, location_id, hash_id, incident_id, parsed_data, parsed_at):
        """ Insert piracy incident data parsed by AI from raw text. """
        with self.db_connection_lock:
            conn = self.get_db_connection()
            cur = conn.cursor()
            try:
                location = parsed_data.get('location', {})
                incident_date = _coerce_timestamptz(parsed_data.get('incident_date'), 'incident_date')
                report_date = _coerce_timestamptz(parsed_data.get('report_date'), 'report_date', allow_none=True)
                latitude = location.get('latitude')
                longitude = location.get('longitude')
                attack_type = parsed_data.get('attack_type')
                vessel_type = parsed_data.get('vessel_type')
                vessel_name = parsed_data.get('vessel_name')
                threat_level = parsed_data.get('threat_level')
                violence_level = parsed_data.get('violence_level')
                deaths = parsed_data.get('deaths', 0)
                injuries = parsed_data.get('injuries', 0)
                description = parsed_data.get('description', 'No description provided')
                parser_confidence = parsed_data.get('parser_confidence', 0.0)
                parsed_at_dt = datetime.fromtimestamp(parsed_at, tz=timezone.utc) if parsed_at else datetime.now(timezone.utc)

                cur.execute("""
                            INSERT INTO piracy_incidents (
                                incident_id, hash_id, source_id, location_id,
                                incident_date, report_date, latitude, longitude,
                                attack_type, vessel_type, vessel_name,
                                threat_level, violence_level,
                                deaths, injuries, description,
                                parser_confidence, parsed_at
                            ) VALUES (%s,%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                                ON CONFLICT (incident_id)
                                DO NOTHING;
                            """, (
                                incident_id, hash_id, source_id, location_id,
                                incident_date, report_date, latitude, longitude,
                                attack_type, vessel_type, vessel_name,
                                threat_level, violence_level,
                                deaths, injuries, description,
                                parser_confidence, parsed_at_dt
                            ))
                
                inserted = cur.rowcount == 1
                conn.commit()

                if inserted:
                    self.logger.info(
                        f"Successfully inserted piracy incident {incident_id}"
                    )
                else:
                    self.logger.info(
                        f"Duplicate piracy incident skipped: {incident_id}"
                    )

                return inserted

            except Exception as e:
                self.logger.error(f"Failed to insert piracy incident: {e}")
                import traceback
                traceback.print_exc()
                raise
            finally:
                cur.close()
                conn.close()


    def insert_llm_response(self, grid, prompt, answer, request_id):
        """Insert a new llm response"""
        with self.db_connection_lock:
            conn = self.get_db_connection()
            cur = conn.cursor()
            response_id = str(request_id)
            try: 
                cur.execute("""
                INSERT INTO llm_responses (mgrs_filter, user_prompt, llm_answer)
                VALUES (%s, %s, %s)
                RETURNING id;            
            """, (grid, prompt, answer))
                response_id = cur.fetchone()[0]
                conn.commit()
            except Exception as e:
                self.logger.warning(f'Database failed to insert llm response {answer}. \n{e}')
                conn.rollback()
                raise
            finally:
                cur.close()
                conn.close()
        return response_id


    #commented additions/changes for dynamic tool selection functionality:

    def insert_pending_request(self, grid, prompt, request_id):
        """Insert a pending request record"""
        #"""Insert a pending request and record which scrapers are required."""
        #weather_required = "scrape.weather" in selected_tools
        #wave_required = "scrape.wave" in selected_tools
        with self.db_connection_lock:
            conn = self.get_db_connection()
            cur = conn.cursor()
            try: 

            #     cur.execute("""
            #     INSERT INTO request_tracker (request_id, grid,prompt, weather_required,
            #         wave_required, weather_done, wave_done, status, updated_at
            #     )
            #     VALUES (
            #         %s, %s, %s, %s, %s, FALSE, FALSE, 'pending', NOW())
            #     ON CONFLICT (request_id) DO NOTHING;
            # """, (request_id, grid, prompt, weather_required, wave required))
                
                cur.execute("""
                INSERT INTO request_tracker (request_id, grid, prompt, weather_done, wave_done,  status, updated_at)
                VALUES (%s, %s, %s, FALSE, FALSE, 'pending', NOW())
                ON CONFLICT (request_id) DO NOTHING;
                """, (request_id, grid, prompt))
                conn.commit()
            except Exception as e:
                self.logger.warning(f'Database failed to insert {request_id}. \n{e}')
                conn.rollback()
                raise
            finally:
                cur.close()
                conn.close()

    # -- Read Query Helpers --
    
    # def read_cyclone_data(self) -> list:
    #     conn = self.get_db_connection()
    #     cur = conn.cursor()
    #     cyclone_data = None
    #     try:
    #         # Cyclone data
    #         cur.execute("""
    #             SELECT s.url, cf.system_name, cf.fix_time, l.grid
    #             FROM cyclone_fix cf
    #             JOIN sources s ON cf.source_id = s.source_id
    #             JOIN locations l ON cf.location_id = l.location_id
    #             ORDER BY cf.created_at;
    #         """)
    #         cyclone_data = cur.fetchall()
    #         self.logger.info(f'Found {len(cyclone_data)} rows in Cyclone data')
    #     except Exception as e:
    #         print(f"Error can't read query {e}")
    #     finally:
    #         cur.close()
    #         conn.close()
    #
    #     return cyclone_data

    def read_weather_data(self) -> list:
        conn = self.get_db_connection()
        cur = conn.cursor()
        weather_data = None
        try:
            # Weather data
            cur.execute("""
                SELECT s.url, l.grid, wr.reading_time, 
                    wr.temperature_2m, wr.pressure_msl, wr.wind_speed_10m
                FROM weather_readings wr
                JOIN sources s ON wr.source_id = s.source_id
                JOIN locations l ON wr.location_id = l.location_id
                ORDER BY wr.reading_time DESC;
            """)
            weather_data = cur.fetchall()
            self.logger.info(f'Found {len(weather_data)} rows in Weather data')

        except Exception as e:
            print(f"Error can't read weather data query {e}")
        finally:
            cur.close()
            conn.close()
        return weather_data

    def read_wave_data(self) -> list:
        conn = self.get_db_connection()
        cur = conn.cursor()
        wave_data = None
        try:
            cur.execute("""
                SELECT s.url, l.grid, wr.reading_time,
                    wr.wave_height, wr.wave_direction, wr.wave_period,
                    wr.wind_wave_height, wr.swell_wave_height, wr.sea_surface_temperature,
                    wr.ocean_current_velocity, wr.ocean_current_direction
                FROM wave_readings wr
                JOIN sources s ON wr.source_id = s.source_id
                JOIN locations l ON wr.location_id = l.location_id
                ORDER BY wr.reading_time DESC;
            """)
            wave_data = cur.fetchall()
            self.logger.info(f'Found {len(wave_data)} rows in Wave data')
        except Exception as e:
            print("Error can't read wave data query {e}")
        finally:
            cur.close()
            conn.close()

        return wave_data

    def read_piracy_data(self) -> list:
        conn = self.get_db_connection()
        cur = conn.cursor()
        piracy_data = None
        try:
            cur.execute("""
                SELECT s.url, l.grid, pi.incident_date,
                    pi.latitude, pi.longitude, pi.nav_area,
                    pi.attack_type, pi.target_type, pi.target_name,
                    pi.deaths, pi.injuries, pi.incident_description
                FROM piracy_incidents pi
                JOIN sources s ON pi.source_id = s.source_id
                JOIN locations l ON pi.location_id = l.location_id
                ORDER BY pi.incident_date DESC;
            """)
            piracy_data = cur.fetchall()
            self.logger.info(f'Found {len(piracy_data)} rows in Piracy Incidents')
        except Exception as e:
            print("Error can't read piracy incident data query {e}")
        finally:
            cur.close()
            conn.close()

        return piracy_data

    #Retrieves  all piracy incidents that can be displayed geographically.
    def read_piracy_incident_for_map(self) -> list:
        #Opens a connetion to PostgreSQL database
        conn = self.get_db_connection()
        #Creates a database cursor, the cursor is the object used to execute SQL commands and retrieve results
        cur = conn.cursor()
        piracy_data = None
        try:
            #Tells PostgreSQL to execute the SQL query
            cur.execute("""
                SELECT pi.incident_id, pi.incident_date, pi.latitude, pi.longitude, pi.attack_type, pi.vessel_type, pi.vessel_name,
                       pi.threat_level, pi.violence_level, pi.deaths, pi.injuries, pi.description, pi.parser_confidence,
                       l.grid, s.url
                FROM piracy_incidents pi
                JOIN locations l ON pi.location_id = l.location_id
                JOIN sources s ON pi.source_id = s.source_id
                WHERE pi.latitude IS NOT NULL AND pi.longitude IS NOT NULL
                ORDER BY pi.incident_date DESC;
            """)
            #Retrieves every matching database row
            rows = cur.fetchall()
            #Extracts the column names returned by PostgreSQL, cur.description contains metadata about each returned SQL column
            columns = [desc[0] for desc in cur.description]

            #Converts every SQL tuple into a dictionary
            return [
                #Takes 1 row and simplified column and pairs them for every incident
                dict(zip(columns, row))
                for row in rows
            ]
        finally:
            #Closes database cursor and PostgreSQL connection
            cur.close()
            conn.close()

    # -- Scrape Check Helper --

    def check_for_scraped_data(self, location_id):
        conn = self.get_db_connection()
        cur = conn.cursor()
        reading_count = None
        try:
            cur.execute("""
                SELECT COUNT(*) FROM weather_readings WHERE location_id = %s
            """, (location_id,))
            weather_count = cur.fetchone()[0]
            cur.execute("""
                SELECT COUNT(*) FROM wave_readings WHERE location_id = %s
            """, (location_id,))
            wave_count = cur.fetchone()[0]
            cur.execute("""
                SELECT COUNT(*) FROM piracy_incidents WHERE location_id = %s
            """, (location_id,))
            piracy_count = cur.fetchone()[0]
            self.logger.info(f'Weather count: {weather_count}')
            self.logger.info(f'Wave count: {wave_count}')
            self.logger.info(f'Piracy incident count: {piracy_count}')

            reading_count = weather_count + wave_count + piracy_count
        except Exception as e:
            print(f"Error reading scraped data {e}")
        finally:
            cur.close()
            conn.close()
        return reading_count

    # -- GET Helpers --

    def get_hash_by_url_grid(self, source_id, location_id):
        """Retrieve existing hash for a source+grid"""
        conn = self.get_db_connection()
        cur = conn.cursor()
        result = None
        cur.execute('''
            SELECT hash_id, current_hash, last_updated
            FROM source_hashes
            where source_id = %s AND location_id = %s;
            ''', (source_id, location_id))
        result = cur.fetchone()
        cur.close()
        conn.close()
        return result 

    def get_location_id(self, grid):
        """Look up location_id for a grid"""
        conn = self.get_db_connection()
        cur = conn.cursor()
        location_id = None
        try:
            cur.execute("SELECT location_id FROM locations WHERE grid = %s", (grid,))
            result = cur.fetchone()
            if result is not None:
                location_id = result[0]
        except Exception as e:
            self.logger.warning(f"Error reading locations \n {e}")
        finally:
            cur.close()
            conn.close()

        return location_id

    def get_source_id(self, url):
        """Get source_id for URL"""
        conn = self.get_db_connection()
        cur = conn.cursor()
        source_id = None

        try:
            cur.execute("SELECT source_id FROM sources WHERE url = %s", (url,))
            result = cur.fetchone()
            if result is not None:
                source_id = result[0]
        except Exception as e:
            self.logger.warning(f"Error reading sources \n {e}")
        finally:
            cur.close()
            conn.close()

        return source_id

    def get_weather_data(self, location_id):
        """Fetch all weather rows for a location"""
        conn = self.get_db_connection()
        cur = conn.cursor()
        results = None
        columns = None
        self.logger.info(f"Getting weather readings for: {location_id}.")
        try:
            cur.execute("""
            SELECT wr.temperature_2m, wr.apparent_temperature, wr.precipitation_probability, wr.precipitation, wr.pressure_msl, wr.surface_pressure,
            wr.visibility, wr.wind_speed_10m, wr.wind_speed_80m, wr.wind_speed_120m, wr.wind_speed_180m, wr.wind_direction_10m, wr.wind_direction_80m, 
            wr.wind_direction_120m, wr.wind_direction_180m, wr.wind_gusts_10m, l.grid, s.url
            FROM weather_readings wr
            JOIN locations l ON wr.location_id = l.location_id
            JOIN sources s ON wr.source_id = s.source_id
            WHERE wr.location_id = %s;
            """,(location_id,))
            results = cur.fetchall()
            columns = [desc[0] for desc in cur.description]
        except Exception as e:
            self.logger.warning(f"Error reading weather data \n {e}")
        finally:
            cur.close()
            conn.close()

        return results, columns

    def get_wave_data(self, location_id):
        """Fetch all wave rows for a location"""
        conn = self.get_db_connection()
        cur = conn.cursor()
        results = None
        columns = None
        
        self.logger.info(f"Getting wave readings for: {location_id}.")
        try:
            cur.execute("""
            SELECT wr.wave_height, wr.wave_direction, wr.wave_period,
            wr.wind_wave_peak_period, wr.wind_wave_height, wr.wind_wave_direction, wr.wind_wave_period,
            wr.swell_wave_height, wr.swell_wave_direction, wr.swell_wave_period, wr.swell_wave_peak_period,
            wr.secondary_swell_wave_height, wr.secondary_swell_wave_period, wr.secondary_swell_wave_direction,
            wr.tertiary_swell_wave_height, wr.tertiary_swell_wave_period, wr.tertiary_swell_wave_direction,
            wr.sea_surface_temperature, wr.ocean_current_velocity, wr.ocean_current_direction, wr.sea_level_height_msl,
            l.grid, s.url
            FROM wave_readings wr
            JOIN locations l ON wr.location_id = l.location_id       
            JOIN sources s ON wr.source_id = s.source_id

            WHERE wr.location_id = %s;        
            """, (location_id,))
            results = cur.fetchall()
            columns = [desc[0] for desc in cur.description]

            self.logger.info(f"Found wave readings: \nData Type:{type(results)}\nData: {results}.")
            self.logger.info(f"Found wave readings: \nData Type:{type(columns)}\nData: {columns}.")
        except Exception as e:
            self.logger.warning(f"Error reading wave data \n {e}")
        finally:
            cur.close()
            conn.close()

        return results, columns

    def get_piracy_data(self, incident_id):
        """Fetch all piracy rows for a source"""
        conn = self.get_db_connection()
        cur = conn.cursor()
        results = None
        columns = None

        self.logger.info(f"Getting piracy incident data for source: {incident_id}.")
        try:

        #needed to have the joins for locations and sources or else grid wasn't being passed.
            cur.execute("""
                        SELECT pi.incident_id, pi.source_id, pi.incident_date, pi.report_date,
                               pi.latitude, pi.longitude, pi.attack_type, pi.vessel_type, pi.vessel_name,
                               pi.threat_level, pi.violence_level, pi.deaths, pi.injuries, pi.description,
                               pi.parser_confidence, pi.parsed_at,
                               l.grid, s.url
                        FROM piracy_incidents pi
                        JOIN locations l ON pi.location_id = l.location_id
                        JOIN sources s ON pi.source_id = s.source_id
                        WHERE pi.incident_id = %s;
                        """, (str(incident_id),))

            results = cur.fetchall()
            columns = [desc[0] for desc in cur.description]
            self.logger.info(f"Found piracy incident data: \nData Type:{type(results)}\nData: {results}.")
        except Exception as e:
            self.logger.warning(f"Error reading piracy incident data \n {e}")
        finally:
            cur.close()
            conn.close()
        return results, columns

    #Commented changes to make for dynamic tool selection
    def get_pending_request(self, request_id):
        """Fetch pending request record"""
        conn = self.get_db_connection()
        cur = conn.cursor()
        row = None
        self.logger.info(f"Checking pending request {request_id}.")
        
        #add weather_required and wave_required to below SELECT
        try:
            cur.execute("""
                SELECT grid, prompt, weather_done, wave_done
                FROM request_tracker
                WHERE request_id = %s;
            """, (request_id,))
            row = cur.fetchone()
        except Exception as e:
            self.logger.warning(f"Error reading request data \n {e}")
        finally:
            cur.close()
            conn.close()

        if not row:
            self.logger.warning(f"No request found matchine {request_id}")
            return row
        self.logger.info(f"Request Pending: {request_id}")
        return row

    def update_pending_request(self, request_id, weather_done: bool, wave_done: bool):
        """Update a pending request"""
        with self.db_connection_lock:
            conn = self.get_db_connection()
            cur = conn.cursor()
            self.logger.info(f"Updating pending request {request_id}.\nWeather: {weather_done}\nWave: {wave_done}")
            try: 
                if weather_done:
                    cur.execute("""
                        UPDATE request_tracker
                        SET weather_done = True,
                            updated_at = NOW()
                        WHERE request_id = %s;
                    """, (request_id,))
                if wave_done:
                    cur.execute("""
                        UPDATE request_tracker
                        SET wave_done = True,
                            updated_at = NOW()
                        WHERE request_id = %s;
                    """, (request_id,))

                conn.commit()
                #add weather_required, wave_required to below line
                grid, prompt, weather, wave= self.get_pending_request(request_id)
                if weather and wave:
                    cur.execute("""
                        UPDATE request_tracker
                        SET completed_at = NOW()
                        WHERE request_id = %s;
                    """, (request_id,))
                    
                    conn.commit()

            except Exception as e:
                self.logger.warning(f'Database failed to update pending request {request_id}. \n{e}')
                conn.rollback()
                raise
            finally:
                cur.close()
                conn.close()

    def delete_pending_request(self, request_id):
        """Delete completed pending request"""
        with self.db_connection_lock:
            conn = self.get_db_connection()
            cur = conn.cursor()
            self.logger.info(f"Deleting pending request {request_id}.")
            try: 
                cur.execute("""
                    DELETE FROM request_tracker
                    WHERE request_id = %s;
                """, (request_id,))
                conn.commit()
            except Exception as e:
                self.logger.warning(f'Database failed to delete pending request {request_id}. \n{e}')
                conn.rollback()
                raise
            finally:
                cur.close()
                conn.close()

    def get_value_safely(self, message_key, message_data):
        value = message_data.get(message_key, "No Data")
        try:
            if value is None:
                return None
            if isinstance(value, str):
                if value.strip() == "No Data":
                    return None
                
            self.logger.info(f"Wave data, {message_key}: {value}")
            return Decimal(str(value))
        except Exception as e:
            self.logger.error(f"Failed to get wave data from message: {e}")
