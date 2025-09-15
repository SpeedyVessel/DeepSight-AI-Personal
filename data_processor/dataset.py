# This script is the data processor for the sample data.
# It connects to a PostgreSQL database, builds a schema from a .sql file,
# loads data from a .csv file, and provides an interactive tool to query the data.

import psycopg2 # PostgreSQL adapter for Python (used to connect, run queries and work with the database)
import csv # For reading CSV files

# Database Configuration
DB_NAME = "deepsightai_db"
DB_USER = "postgres"
DB_PASSWORD = "547" 
DB_HOST = "localhost"
DB_PORT = "5432"
CSV_FILEPATH = 'sampledata.csv' 

def get_or_create_id(cur, table, pk_column, unique_column, unique_value, other_columns=[], other_values=()):
    # Get an existing ID if the row is already in the table,
    # otherwise insert a new row and return its ID.
    # Helps avoid duplicate entries for stations and dates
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
            dbname=DB_NAME, user=DB_USER, password=DB_PASSWORD, host=DB_HOST, port=DB_PORT
        )
        cur = conn.cursor()

        # Build the database schema from the SQL file
        with open('Tables.sql', 'r') as f:
            cur.execute(f.read())
        
        # Open and read the CSV file
        with open(CSV_FILEPATH, 'r', encoding='utf-8') as f:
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

        # User Input Loop
        while True:
            # Prompt the user to enter a station code
            code = input("Enter a station code to query (or type 'quit' to exit): ").strip().upper()
            
            if code in ['QUIT', 'EXIT', 'Q']:
                break # Exit the loop if the user types 'quit'
            
            # Call the function to query and display the data for the entered code
            query_station_data(cur, code)

        cur.close()

    except Exception as e:
        print(f"!!! An error occurred: {e}")
    finally:
        if conn is not None:
            conn.close()
            print("\nDatabase connection closed.")

if __name__ == "__main__":
    main()

