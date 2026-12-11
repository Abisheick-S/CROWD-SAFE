
import sqlite3

connection = sqlite3.connect("crowdsafe.db")
cursor = connection.cursor()

# Display all database tables
cursor.execute("""
    SELECT name FROM sqlite_master
    WHERE type='table'
""")

tables = cursor.fetchall()

print("\n===== CROWDSAFE DATABASE TABLES =====")

for table in tables:
    table_name = table[0]
    print("\nTABLE:", table_name)

    cursor.execute(f"PRAGMA table_info({table_name})")

    columns = cursor.fetchall()

    for column in columns:
        print(
            "Column:", column[1],
            "| Type:", column[2],
            "| Primary Key:", column[5]
        )

connection.close()
