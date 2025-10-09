import psycopg2
import csv
import os
import sys
from dotenv import load_dotenv

from geopy.geocoders import Nominatim
from geopy.extra.rate_limiter import RateLimiter
import mgrs

def get_or_create_id(cur, table, pk_column, unique_column, unique_value, other_columns=[], other_values=()):
    
    # Checks if a row with a unique value exists. If it does, returns its primary key.
    
    cur.execute(f"SELECT {pk_column} FROM {table} WHERE {unique_column} = %s;", (unique_value,))
    result = cur.fetchone()
    if result:
        return result[0]
    else:
        all_columns = [unique_column] + other_columns
        all_values = (unique_value,) + other_values
        placeholders = ', '.join(['%s'] * len(all_values))
        insert_query = f"INSERT INTO {table} ({', '.join(all_columns)}) VALUES ({placeholders}) RETURNING {pk_column};"
        cur.execute(insert_query, all_values)
        return cur.fetchone()[0]

def query_data_by_grid(cur, grid_string):
    
    # Queries the database for all weather readings from stations that fall within a given MGRS grid zone. 
    
    print(f"\n--- Querying data within grid zone: {grid_string} ---")
    
    query = """
        SELECT
            s.city, s.state, s.grid_coordinates, s.latitude, s.longitude, d.full_date,
            wr.observation_timestamp,
            wr.avg_temp, wr.max_temp, wr.min_temp,
            wr.wind_speed, wr.precipitation
        FROM weather_readings wr
        JOIN stations s ON wr.station_id = s.station_id
        JOIN dates d ON wr.date_id = d.date_id
        WHERE s.grid_coordinates LIKE %s;
    """
    
    search_pattern = f"{grid_string}%"
    cur.execute(query, (search_pattern,))
    results = cur.fetchall()
    
    if not results:
        print(f"No data found for grid zone '{grid_string}'. Please check the coordinate and try again.")
        return

    for row in results:
        print(
            f"  Location: {row[0]}, {row[1]} | Grid: {row[2]} | Lat/Lon: {row[3]}, {row[4]}\n"
            f"  Date: {row[5]} | Timestamp: {row[6]}\n"
            f"  > Temp (Avg/Max/Min): {row[7]}°F / {row[8]}°F / {row[9]}°F\n"
            f"  > Wind Speed: {row[10]} mph | Precipitation: {row[11]} in\n"
        )
        
def main():
    # Connects to the DB, resets tables, and loads weather data from the CSV.

    load_dotenv()
    
    # Initialize the geocoding and MGRS conversion tools 
    geolocator = Nominatim(user_agent="deepsight_ai_project/1.0")
    geocode = RateLimiter(geolocator.geocode, min_delay_seconds=1)
    mgrs_converter = mgrs.MGRS()
    
    conn = None
    try:
        conn = psycopg2.connect(
            dbname=os.getenv("DB_NAME"), user=os.getenv("DB_USER"), 
            password=os.getenv("DB_PASSWORD"), host=os.getenv("DB_HOST"), port=os.getenv("DB_PORT")
        )
        cur = conn.cursor()

        with open('Tables.sql', 'r') as f:
            cur.execute(f.read())
        
        with open('sampledata.csv', 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            
            print("Starting data load and dynamic geo-conversion")
            for i, row in enumerate(reader):
                # Skip any rows that are empty or are missing a date ---
                if not row or not row.get('DateFull'):
                    print(f"Row {i+1}: Skipping empty or dateless row.")
                    continue
                
                lat, lon, grid = None, None, None

                if 'Latitude' in row and row['Latitude']:
                    lat, lon, grid = row['Latitude'], row['Longitude'], row['GridCoordinates']
                else:
                    try:
                        location_query = f"{row.get('StationCity', '')}, {row.get('StationState', '')}"
                        if location_query.strip() != ",":
                            location = geocode(location_query)
                            if location:
                                lat, lon = location.latitude, location.longitude
                                grid = mgrs_converter.toMGRS(lat, lon)
                                print(f"Row {i+1}: Dynamically converted '{location_query}' to MGRS '{grid}'")
                            else:
                                print(f"Row {i+1}: Could not geocode '{location_query}'.")
                    except Exception as e:
                        print(f"Row {i+1}: Error converting '{location_query}': {e}")
                
                date_id = get_or_create_id(cur, 'dates', 'date_id', 'full_date', row['DateFull'],
                    ['year', 'month', 'week_of_year'],
                    (row['DateYear'], row['DateMonth'], row['DateWeek']))
                
                station_id = get_or_create_id(cur, 'stations', 'station_id', 'station_code', row['StationCode'],
                    ['city', 'state', 'location_coordinates', 'latitude', 'longitude', 'grid_coordinates'],
                    (row['StationCity'], row['StationState'], row['StationLocation'], lat, lon, grid))

                full_timestamp = f"{row['DateFull']} {row['Timestamp']}"
                cur.execute(
                    """
                    INSERT INTO weather_readings (date_id, station_id, precipitation, avg_temp, max_temp, min_temp, wind_direction, wind_speed, observation_timestamp)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);
                    """,
                    (date_id, station_id, row['DataPrecipitation'], row['AvgTemp'], row['MaxTemp'], row['MinTemp'], row['WindDirection'], row['WindSpeed'], full_timestamp)
                )
        conn.commit()
        print("--- Data Loaded Successfully ---\n")

        if sys.stdin.isatty():
            print("--- Interactive mode: Search by MGRS Grid Zone ---")
            while True:
                try:
                    grid_query = input("Enter an MGRS grid zone to query (or 'quit' to exit): ").strip().upper()
                    if grid_query in ['QUIT', 'EXIT', 'Q']:
                        break
                    if grid_query:
                        query_data_by_grid(cur, grid_query)
                except (EOFError, KeyboardInterrupt):
                    print("\nExiting interactive session.")
                    break
        else:
            print("--- Running in non-interactive mode. Script will now exit. ---")

        cur.close()

    except FileNotFoundError as e:
        print(f"ERROR: Could not find a required file. Please check that '{e.filename}' is in the correct folder.")
    except Exception as e:
        print(f"!!! An error occurred: {e}")
    finally:
        if conn is not None:
            conn.close()
            print("\nDatabase connection closed.")

if __name__ == "__main__":
    main()

