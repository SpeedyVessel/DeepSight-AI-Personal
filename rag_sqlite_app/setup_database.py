import sqlite3
import os

DB_FILE = os.getenv('DB_PATH', '/app/data/maritime_data.db')

def create_database():
    """Creates the SQLite database and a 'reports' table if they don't exist."""
    # Check if the database file already exists. If so, delete it to start fresh.
    if os.path.exists(DB_FILE):
        print(f"Database file '{DB_FILE}' already exists. Deleting it to create a fresh one.")
        os.remove(DB_FILE)

    # Establish a new connection, which creates the database file.
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    # Create the 'reports' table
    cursor.execute('''
        CREATE TABLE reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            source TEXT NOT NULL,
            report_type TEXT NOT NULL,
            content TEXT NOT NULL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
        )
    ''')

    print(f"Database '{DB_FILE}' and table 'reports' created successfully.")
    conn.commit()
    conn.close()

def insert_sample_data():
    """Inserts sample weather and piracy reports into the database."""
    conn = sqlite3.connect(DB_FILE)
    cursor = conn.cursor()

    sample_reports = [
        (
            'https://www.metoc.navy.mil/site', 'Weather',
            'Tropical Storm Arion forming in the South Atlantic. Winds reaching 65 knots. '
            'Vessels should alter course to avoid the projected path. Sea swells of 4 meters expected.'
        ),
        (
            'https://icc-ccs.org/piracy-reporting-centre', 'Piracy',
            'Armed pirates in a small skiff attempted to board a cargo vessel near the Strait of Malacca. '
            'The crew successfully evaded the boarding attempt. All mariners in the area should exercise extreme caution.'
        ),
        (
            'https://www.ukmto.org', 'Piracy',
            'A merchant vessel has reported a suspicious approach by two speedboats off the coast of Somalia. '
            'The vessel has increased speed and is taking evasive maneuvers. Naval forces in the region have been alerted.'
        ),
         (
            'https://ocean.weather.gov', 'Weather',
            'High-pressure system over the North Pacific is causing calm seas and clear skies. '
            'Ideal transit conditions for the next 72 hours. Visibility is excellent.'
        )
    ]

    cursor.executemany('''
        INSERT INTO reports (source, report_type, content) VALUES (?, ?, ?)
    ''', sample_reports)

    print(f"Inserted {len(sample_reports)} sample reports into the database.")
    conn.commit()
    conn.close()

if __name__ == "__main__":
    create_database()
    insert_sample_data()
    print("\nDatabase setup is complete. You can now run the main RAG application.")

