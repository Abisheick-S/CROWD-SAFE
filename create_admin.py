
import sqlite3
import os
from getpass import getpass
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "crowdsafe.db")

print("DATABASE USED:", DB_PATH)

username = input("Enter username: ").strip()
password = getpass("Enter a new password: ")
confirm = getpass("Confirm password: ")

if not username or not password:
    print("Username and password cannot be empty.")
    raise SystemExit

if password != confirm:
    print("Passwords do not match.")
    raise SystemExit

connection = sqlite3.connect(DB_PATH)

try:
    connection.execute("""
        CREATE TABLE IF NOT EXISTS admin_users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        )
    """)

    password_hash = generate_password_hash(password)

    connection.execute("""
        INSERT INTO admin_users (username, password_hash)
        VALUES (?, ?)
        ON CONFLICT(username)
        DO UPDATE SET password_hash = excluded.password_hash
    """, (username, password_hash))

    connection.commit()
    print("ADMIN ACCOUNT SAVED SUCCESSFULLY!")

except Exception as error:
    print("ERROR:", error)

finally:
    connection.close()
