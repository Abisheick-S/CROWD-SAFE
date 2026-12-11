
import sqlite3

connection = sqlite3.connect("crowdsafe.db")
connection.row_factory = sqlite3.Row

meetings = connection.execute("""
    SELECT id, event_name, access_code
    FROM events
""").fetchall()

print("\n--- REGISTERED MEETINGS ---")

for meeting in meetings:
    print(
        "Meeting ID:", meeting["id"],
        "| Name:", meeting["event_name"],
        "| Access Code:", meeting["access_code"]
    )

connection.close()
