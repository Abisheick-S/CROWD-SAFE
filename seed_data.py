
import sqlite3

connection = sqlite3.connect("crowdsafe.db")
cursor = connection.cursor()

# Add sample visitors
cursor.executemany("""
INSERT OR IGNORE INTO users (name, email, role)
VALUES (?, ?, ?)
""", [
    ("Arun", "arun@example.com", "visitor"),
    ("Kumar", "kumar@example.com", "visitor"),
    ("Priya", "priya@example.com", "visitor")
])

# Add medical centres
cursor.executemany("""
INSERT INTO locations (name, category, latitude, longitude)
VALUES (?, ?, ?, ?)
""", [
    ("Medical Centre 1", "Medical", 11.6643, 78.1460),
    ("Medical Centre 2", "Medical", 11.6650, 78.1470)
])

# Add police staff
cursor.executemany("""
INSERT INTO staff (name, role, phone)
VALUES (?, ?, ?)
""", [
    ("Police Team 1", "Police Officer", "9000000001"),
    ("Police Team 2", "Police Officer", "9000000002")
])

# Add emergency report
cursor.execute("""
INSERT INTO emergency_reports
(report_type, description, status)
VALUES (?, ?, ?)
""", (
    "Medical Assistance",
    "Sample medical assistance request",
    "Pending"
))

connection.commit()
connection.close()

print("CrowdSafe sample data added successfully!")
