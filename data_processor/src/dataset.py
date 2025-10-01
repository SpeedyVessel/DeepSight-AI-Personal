import psycopg2
import csv
import sys
import os
from dotenv import load_dotenv

load_dotenv('../../.env')


def get_or_create_id(cur, table, pk_column, unique_column, unique_value, other_columns, other_values):
    
    cur.execute(f"SELECT {pk_column} FROM {table} WHERE {unique_column} = %s;", (unique_value,))
    result = cur.fetchone()
    if result:
        return result[0]
    else:
        # Insert new row if not found
        all_columns = [unique_column] + other_columns
        all_values = (unique_value,) + other_values
        insert_query = f"INSERT INTO {table} ({', '.join(all_columns)}) VALUES ({', '.join(['%s'] * len(all_values))}) RETURNING {pk_column};"
        cur.execute(insert_query, all_values)
        return cur.fetchone()[0]

def query_station_data(cur, station_code):
    # Looks up and print all weather readings for a given station code.
    print(f"\n--- Querying all data for Station Code: {station_code} ---")
    
    query = """
        SELECT
            s.city, s.state, d.full_date,
            wr.observation_timestamp,
            wr.avg_temp, wr.max_temp, wr.min_temp,
            wr.wind_speed, wr.precipitation
        FROM weather_readings wr
        JOIN stations s ON wr.station_id = s.station_id
        JOIN dates d ON wr.date_id = d.date_id
        WHERE s.station_code = %s;
    """
    
    cur.execute(query, (station_code,))
    results = cur.fetchall()
    
    if not results:
        print(f"No data found for station code '{station_code}'. Please check the code and try again.")
        return

    # Print all results found for the station
    for row in results:
        print(
            f"  Location: {row[0]}, {row[1]} | Date: {row[2]}\n"
            f"  > Timestamp: {row[3]}\n"
            f"  > Avg Temp: {row[4]}°F, Max Temp: {row[5]}°F, Min Temp: {row[6]}°F\n"
            f"  > Wind Speed: {row[7]} mph, Precipitation: {row[8]} in\n"
        )

def main():
    # Connects to the DB, resets tables, and loads weather data from the CSV.
    conn = None
    try:
        # Connect to postgreSQL database
        conn = psycopg2.connect(
            dbname=os.getenv("DB_NAME"), user=os.getenv("DB_USER"), password=os.getenv("DB_PASSWORD"), host=os.getenv("DB_HOST"), port=os.getenv("DB_PORT")
        )
        cur = conn.cursor()

        # Build the database schema from the SQL file
        with open('Tables.sql', 'r') as f:
            cur.execute(f.read())
        
        # Open and read the CSV file
        with open(os.getenv("CSV_FILEPATH"), 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            
            print("Starting data load from CSV...")
            for row in reader:
                # Use the database cursor 'cur' to get or create the date ID in the 'dates' table.
                date_id = get_or_create_id(cur, 'dates', 'date_id', 'full_date', row['DateFull'],
                    ['year', 'month', 'week_of_year'],
                    (row['DateYear'], row['DateMonth'], row['DateWeek']))
                
                # Use the database cursor 'cur' to get or create the station ID in the 'stations' table.
                station_id = get_or_create_id(cur, 'stations', 'station_id', 'station_code', row['StationCode'],
                    ['city', 'state', 'location_coordinates'],
                    (row['StationCity'], row['StationState'], row['StationLocation']))

                # Combine the date and time from the CSV to create a valid timestamp
                full_timestamp = f"{row['DateFull']} {row['Timestamp']}"

                # Insert the main weather reading, linking all the IDs
                cur.execute(
                    """
                    INSERT INTO weather_readings (date_id, station_id, precipitation, avg_temp, max_temp, min_temp, wind_direction, wind_speed, observation_timestamp)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s);
                    """,
                    (date_id, station_id, row['DataPrecipitation'], row['AvgTemp'], row['MaxTemp'], row['MinTemp'], row['WindDirection'], row['WindSpeed'], full_timestamp)
                )
        # save all changes to the database
        conn.commit()
        print("--- Data Loaded Successfully ---\n")

       # This new block checks if the script is running in an interactive terminal.
        if sys.stdin.isatty():
            #If interactive, run the original query loop.
            print("--- Interactive mode detected. Ready for queries. ---")
            while True:
                try:
                    code = input("Enter a station code to query (or type 'quit' to exit): ").strip().upper()
                    if code in ['QUIT', 'EXIT', 'Q']:
                        break
                    query_station_data(cur, code)
                except (EOFError, KeyboardInterrupt):
                    print("\nExiting interactive session.")
                    break
        else:
            # If not interactive, print a message and exit gracefully.
            print("--- Running in non-interactive mode. Script will now exit. ---")

        cur.close()
    except Exception as e:
        print(f"!!! An error occurred: {e}")
    finally:
        if conn is not None:
            conn.close()
            print("\nDatabase connection closed.")

if __name__ == "__main__":
    main()
