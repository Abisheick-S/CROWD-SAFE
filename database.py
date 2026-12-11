
import sqlite3

def create_database():
    connection = sqlite3.connect("crowdsafe.db")
    cursor = connection.cursor()

    # Events table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS events (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        event_name TEXT NOT NULL,
        location TEXT,
        event_date TEXT
    )
    """)

    # Users table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE,
        role TEXT DEFAULT 'visitor'
    )
    """)

    # Emergency locations table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS locations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        category TEXT NOT NULL,
        latitude REAL,
        longitude REAL
    )
    """)

    # Emergency reports table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS emergency_reports (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        report_type TEXT NOT NULL,
        description TEXT,
        latitude REAL,
        longitude REAL,
        status TEXT DEFAULT 'Pending',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # Staff table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS staff (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        role TEXT,
        phone TEXT
    )
    """)

    # Emergency routes table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS routes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        route_name TEXT NOT NULL,
        start_point TEXT,
        end_point TEXT,
        status TEXT DEFAULT 'Pending Verification'
    )
    """)

    # Migrate existing emergency_reports database
    cursor.execute("PRAGMA table_info(emergency_reports)")
    columns = [row[1] for row in cursor.fetchall()]

    if "latitude" not in columns:
        cursor.execute(
            "ALTER TABLE emergency_reports ADD COLUMN latitude REAL"
        )

    if "longitude" not in columns:
        cursor.execute(
            "ALTER TABLE emergency_reports ADD COLUMN longitude REAL"
        )

    connection.commit()
    connection.close()

    print("CrowdSafe database created successfully!")

if __name__ == "__main__":
    create_database()
