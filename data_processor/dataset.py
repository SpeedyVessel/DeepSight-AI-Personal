import psycopg2
import csv

DB_NAME = "deepsightai_db"
DB_USER = "postgres"
DB_PASSWORD = "547" 
DB_HOST = "localhost"
DB_PORT = "5432"
CSV_FILEPATH = 'sampledata.csv'

def get_or_create_id(cur, table, pk_column, unique_column, unique_value, other_columns, other_values):
    
    cur.execute(f"SELECT {pk_column} FROM {table} WHERE {unique_column} = %s;", (unique_value,))
    result = cur.fetchone()
    if result:
        return result[0]
    else:
        all_columns = [unique_column] + other_columns
        all_values = (unique_value,) + other_values
        insert_query = f"INSERT INTO {table} ({', '.join(all_columns)}) VALUES ({', '.join(['%s'] * len(all_values))}) RETURNING {pk_column};"
        cur.execute(insert_query, all_values)
        return cur.fetchone()[0]

def main():
    conn = None
    try:
        conn = psycopg2.connect(
            dbname=DB_NAME, user=DB_USER, password=DB_PASSWORD, host=DB_HOST, port=DB_PORT
        )
        cur = conn.cursor()

        # Run the new 3-table schema file
        with open('Tables.sql', 'r') as f:
            cur.execute(f.read())
        
        print(f"Opening CSV file: {CSV_FILEPATH}")
        with open(CSV_FILEPATH, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            
            print("Starting data load from CSV...")
            for row in reader:
                # Get or create the date_id
                date_id = get_or_create_id(cur, 'dates', 'date_id', 'full_date', row['DateFull'],
                    ['year', 'month', 'week_of_year'],
                    (row['DateYear'], row['DateMonth'], row['DateWeek']))

                # Get or create the station_id
                station_id = get_or_create_id(cur, 'stations', 'station_id', 'station_code', row['StationCode'],
                    ['city', 'state', 'location_coordinates'],
                    (row['StationCity'], row['StationState'], row['StationLocation']))

                # Insert the weather reading, linking the IDs
                cur.execute(
                    """
                    INSERT INTO weather_readings (date_id, station_id, precipitation, avg_temp, max_temp, min_temp, wind_direction, wind_speed)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s);
                    """,
                    (date_id, station_id, row['DataPrecipitation'], row['AvgTemp'], row['MaxTemp'], row['MinTemp'], row['WindDirection'], row['WindSpeed'])
                )

        conn.commit()
        print("Data loaded successfully.")

        print("\n--- Verification of Inserted Records ---")
        
        cur.execute("SELECT COUNT(*) FROM dates;")
        print(f"- {cur.fetchone()[0]} unique records inserted into the 'dates' table.")
        
        cur.execute("SELECT COUNT(*) FROM stations;")
        print(f"- {cur.fetchone()[0]} unique records inserted into the 'stations' table.")
        
        cur.execute("SELECT COUNT(*) FROM weather_readings;")
        print(f"- {cur.fetchone()[0]} records inserted into the 'weather_readings' table.")

        cur.close()

    except Exception as e:
        print(f"!!! An error occurred: {e}")
    finally:
        if conn is not None:
            conn.close()
            print("\nDatabase connection closed.")

if __name__ == "__main__":
    main()