from flask import (
    Flask,
    render_template,
    render_template_string,
    request,
    redirect,
    url_for,
    flash,
    send_from_directory,
    session
)

import sqlite3
import os
from functools import wraps

from werkzeug.security import generate_password_hash, check_password_hash
import secrets

app = Flask(__name__)

app.secret_key = os.environ.get(
    "SECRET_KEY",
    "change-this-secret-before-deployment"
)
def admin_required(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        if not session.get("admin_id"):
            flash("Please login as Administrator.")
            return redirect(url_for("admin_login"))
        return function(*args, **kwargs)

    return wrapper

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "crowdsafe.db")


def get_database_connection():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection

def check_events_database():

    connection = get_database_connection()

    print("\n===== DATABASE CHECK =====")
    print("Database path:", DB_PATH)

    columns = connection.execute(
        "PRAGMA table_info(events)"
    ).fetchall()

    print("EVENTS TABLE COLUMNS:")

    for column in columns:
        print(column["name"])

    connection.close()


    connection = get_database_connection()

    existing_columns = [
        row["name"]
        for row in connection.execute(
            "PRAGMA table_info(events)"
        ).fetchall()
    ]

    if "access_code" not in existing_columns:
        connection.execute(
            "ALTER TABLE events ADD COLUMN access_code TEXT"
        )

    connection.commit()
    connection.close()

connection = get_database_connection()

columns = [
    row["name"]
    for row in connection.execute(
        "PRAGMA table_info(events)"
    ).fetchall()
]

if "access_code" not in columns:
    connection.execute(
        "ALTER TABLE events ADD COLUMN access_code TEXT"
    )
    connection.commit()

connection.close()

# ==========================================
# ADMINISTRATOR DATABASE
# ==========================================

def create_admin_table():

    connection = get_database_connection()

    connection.execute("""
        CREATE TABLE IF NOT EXISTS admin_users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL
        )
    """)

    connection.commit()
    connection.close()

# ==========================================
# MEETING CREATOR DATABASE
# ==========================================

def init_meeting_creator_schema():

    connection = get_database_connection()

    # Create separate creator accounts
    connection.execute("""
        CREATE TABLE IF NOT EXISTS meeting_creators (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Add creator ownership to existing events table
    existing_columns = [
        row["name"]
        for row in connection.execute(
            "PRAGMA table_info(events)"
        ).fetchall()
    ]

    if "creator_id" not in existing_columns:
        connection.execute("""
            ALTER TABLE events
            ADD COLUMN creator_id INTEGER
        """)

    # One meeting per creator account
    connection.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS
        idx_one_meeting_per_creator
        ON events(creator_id)
        WHERE creator_id IS NOT NULL
    """)

    connection.commit()
    connection.close()

    print("Meeting Creator Database Ready!")
    

# Initialize creator database
init_meeting_creator_schema()


# DASHBOARD
@app.route("/")
def home():
    return render_template("index.html")

    connection = get_database_connection()

    visitors = connection.execute(
        "SELECT COUNT(*) FROM users WHERE role = 'visitor'"
    ).fetchone()[0]

    medical = connection.execute(
        "SELECT COUNT(*) FROM locations WHERE category LIKE '%Medical%'"
    ).fetchone()[0]

    reports = connection.execute(
        "SELECT COUNT(*) FROM emergency_reports"
    ).fetchone()[0]

    police = connection.execute(
        "SELECT COUNT(*) FROM staff WHERE role LIKE '%Police%'"
    ).fetchone()[0]

    connection.close()

    return render_template(
        "index.html",
        visitors=visitors,
        medical=medical,
        reports=reports,
        police=police
    )
# ==========================================
# CROWD SAFE MANAGEMENT DASHBOARD
# ==========================================

# MANAGEMENT TEST ROUTE

@app.route("/management")
@admin_required
def management():

    connection = get_database_connection()

    total_visitors = connection.execute(
        "SELECT COUNT(*) FROM users WHERE role='visitor'"
    ).fetchone()[0]

    total_staff = connection.execute(
        "SELECT COUNT(*) FROM staff"
    ).fetchone()[0]

    total_locations = connection.execute(
        "SELECT COUNT(*) FROM locations"
    ).fetchone()[0]

    total_reports = connection.execute(
        "SELECT COUNT(*) FROM emergency_reports"
    ).fetchone()[0]

    pending_reports = connection.execute(
        "SELECT COUNT(*) FROM emergency_reports WHERE status='Pending'"
    ).fetchone()[0]

    resolved_reports = connection.execute(
        "SELECT COUNT(*) FROM emergency_reports WHERE status='Resolved'"
    ).fetchone()[0]

    connection.close()

    return render_template(
        "management.html",
        total_visitors=total_visitors,
        total_staff=total_staff,
        total_locations=total_locations,
        total_reports=total_reports,
        pending_reports=pending_reports,
        resolved_reports=resolved_reports
    )

# VIEW AND SEARCH VISITORS
@app.route("/visitors")
@admin_required
def visitors():
    search = request.args.get("search", "").strip()

    connection = get_database_connection()
    visitor_list = connection.execute("""
        SELECT id, name, email, role
        FROM users
        WHERE role = 'visitor'
        AND (name LIKE ? OR email LIKE ?)
        ORDER BY id DESC
    """, (f"%{search}%", f"%{search}%")).fetchall()

    connection.close()

    return render_template(
        "visitors.html",
        visitors=visitor_list,
        search=search
    )


# ADD VISITOR
@app.route("/visitors/add", methods=["POST"])
@admin_required
def add_visitor():
    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip()

    if not name:
        flash("Visitor name is required.")
        return redirect(url_for("visitors"))

    connection = get_database_connection()

    try:
        connection.execute("""
            INSERT INTO users (name, email, role)
            VALUES (?, ?, 'visitor')
        """, (name, email or None))

        connection.commit()
        flash("Visitor added successfully!")

    except sqlite3.IntegrityError:
        flash("This email address is already registered.")

    finally:
        connection.close()

    return redirect(url_for("visitors"))


# EDIT VISITOR
@app.route("/visitors/edit/<int:visitor_id>", methods=["GET", "POST"])
@admin_required
def edit_visitor(visitor_id):
    connection = get_database_connection()

    visitor = connection.execute("""
        SELECT * FROM users
        WHERE id = ? AND role = 'visitor'
    """, (visitor_id,)).fetchone()

    if visitor is None:
        connection.close()
        flash("Visitor not found.")
        return redirect(url_for("visitors"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()

        if not name:
            flash("Visitor name is required.")
            connection.close()
            return redirect(url_for("edit_visitor",
                                    visitor_id=visitor_id))

        try:
            connection.execute("""
                UPDATE users
                SET name = ?, email = ?
                WHERE id = ? AND role = 'visitor'
            """, (name, email or None, visitor_id))

            connection.commit()
            flash("Visitor updated successfully!")
            connection.close()

            return redirect(url_for("visitors"))

        except sqlite3.IntegrityError:
            flash("This email address is already registered.")

    connection.close()

    return render_template(
        "edit_visitor.html",
        visitor=visitor
    )


# DELETE VISITOR
@app.route("/visitors/delete/<int:visitor_id>", methods=["POST"])
@admin_required
def delete_visitor(visitor_id):
    connection = get_database_connection()

    connection.execute("""
        DELETE FROM users
        WHERE id = ? AND role = 'visitor'
    """, (visitor_id,))

    connection.commit()
    connection.close()

    flash("Visitor deleted successfully!")

    return redirect(url_for("visitors"))


# ==========================================
# EMERGENCY LOCATION MANAGEMENT
# ==========================================

# VIEW AND SEARCH LOCATIONS

# LOCATION MANAGEMENT
@app.route("/locations")
@admin_required
def locations():

    search = request.args.get("search", "").strip()

    connection = get_database_connection()

    location_list = connection.execute("""
        SELECT locations.id,
               locations.name,
               locations.category,
               locations.latitude,
               locations.longitude,
               locations.event_id,
               events.event_name
        FROM locations
        LEFT JOIN events ON locations.event_id = events.id
        WHERE locations.name LIKE ?
           OR locations.category LIKE ?
        ORDER BY locations.id DESC
    """, (f"%{search}%", f"%{search}%")).fetchall()

    event_list = connection.execute("""
        SELECT id, event_name
        FROM events
        ORDER BY id DESC
    """).fetchall()

    connection.close()

    return render_template(
        "locations.html",
        locations=location_list,
        search=search,
        events=event_list
    )


@app.route("/creator-locations")
def creator_locations():

    if not session.get("creator_id"):
        flash("Please login first.")
        return redirect(url_for("creator_login"))

    connection = get_database_connection()

    meeting = connection.execute("""
        SELECT id, event_name
        FROM events
        WHERE creator_id = ?
    """, (session["creator_id"],)).fetchone()

    if not meeting:
        connection.close()
        flash("No meeting found for this account.")
        return redirect(url_for("creator_dashboard"))

    location_list = connection.execute("""
        SELECT *
        FROM locations
        WHERE event_id = ?
        ORDER BY id DESC
    """, (meeting["id"],)).fetchall()

    connection.close()

    return render_template(
        "creator_locations.html",
        locations=location_list,
        meeting=meeting
    )

@app.route("/creator-reports")
def creator_reports():

    if not session.get("creator_id"):
        return redirect(url_for("creator_login"))

    connection = get_database_connection()

    meeting = connection.execute("""
        SELECT id, event_name
        FROM events
        WHERE creator_id = ?
    """, (session["creator_id"],)).fetchone()

    if not meeting:
        connection.close()
        flash("No meeting found.")
        return redirect(url_for("creator_dashboard"))

    reports = connection.execute("""
        SELECT *
        FROM emergency_reports
        WHERE event_id = ?
        ORDER BY id DESC
    """, (meeting["id"],)).fetchall()

    connection.close()

    return render_template(
        "creator_reports.html",
        reports=reports,
        meeting=meeting
    )

@app.route("/creator-reports/update-status", methods=["POST"])
def update_creator_report_status():

    if not session.get("creator_id"):
        return redirect(url_for("creator_login"))

    report_id = request.form.get("report_id")
    new_status = request.form.get("status")

    allowed_statuses = ["Pending", "In Progress", "Resolved"]

    if new_status not in allowed_statuses:
        flash("Invalid report status.")
        return redirect(url_for("creator_reports"))

    connection = get_database_connection()

    meeting = connection.execute("""
        SELECT id FROM events
        WHERE creator_id = ?
    """, (session["creator_id"],)).fetchone()

    if not meeting:
        connection.close()
        flash("Meeting not found.")
        return redirect(url_for("creator_dashboard"))

    connection.execute("""
        UPDATE emergency_reports
        SET status = ?
        WHERE id = ? AND event_id = ?
    """, (new_status, report_id, meeting["id"]))

    connection.commit()
    connection.close()

    flash("Emergency report status updated successfully!")

    return redirect(url_for("creator_reports"))



@app.route("/creator-locations/add", methods=["GET", "POST"])
def creator_add_location():

    if not session.get("creator_id"):
        return redirect(url_for("creator_login"))

    connection = get_database_connection()

    meeting = connection.execute("""
        SELECT id, event_name
        FROM events
        WHERE creator_id = ?
    """, (session["creator_id"],)).fetchone()

    if not meeting:
        connection.close()
        flash("No meeting found.")
        return redirect(url_for("creator_dashboard"))

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        category = request.form.get("category", "").strip()
        latitude = request.form.get("latitude", "").strip()
        longitude = request.form.get("longitude", "").strip()

        if not all([name, category, latitude, longitude]):
            connection.close()
            flash("Please select a location on the map.")
            return redirect(url_for("creator_add_location"))

        try:
            latitude = float(latitude)
            longitude = float(longitude)

            connection.execute("""
                INSERT INTO locations
                (name, category, latitude, longitude, event_id)
                VALUES (?, ?, ?, ?, ?)
            """, (
                name,
                category,
                latitude,
                longitude,
                meeting["id"]
            ))

            connection.commit()

        except ValueError:
            connection.close()
            flash("Invalid map location.")
            return redirect(url_for("creator_add_location"))

        connection.close()

        flash("Meeting location added successfully!")
        return redirect(url_for("creator_locations"))

    connection.close()

    return render_template(
        "creator_add_location.html",
        meeting=meeting
    )


# ADD LOCATION
@app.route("/locations/add", methods=["POST"])
@admin_required
def add_location():

    name = request.form.get("name", "").strip()
    category = request.form.get("category", "").strip()
    event_id = request.form.get("event_id", "").strip()
    latitude = request.form.get("latitude", "").strip()
    longitude = request.form.get("longitude", "").strip()

    if not name or not category or not event_id:
        flash("Please enter all location details.")
        return redirect(url_for("locations"))

    try:
        event_id = int(event_id)
        latitude = float(latitude)
        longitude = float(longitude)

        if not (-90 <= latitude <= 90):
            raise ValueError()

        if not (-180 <= longitude <= 180):
            raise ValueError()

    except (ValueError, TypeError):
        flash("Please select a valid map location.")
        return redirect(url_for("locations"))

    connection = get_database_connection()

    connection.execute("""
        INSERT INTO locations
        (name, category, latitude, longitude, event_id)
        VALUES (?, ?, ?, ?, ?)
    """, (name, category, latitude, longitude, event_id))

    connection.commit()
    connection.close()

    flash("Meeting location added successfully!")
    return redirect(url_for("locations"))


@app.route("/locations/edit/<int:location_id>", methods=["GET", "POST"])
@admin_required
def edit_location(location_id):

    connection = get_database_connection()

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        category = request.form.get("category", "").strip()

        if not name or not category:
            flash("Location name and category are required.")
            connection.close()
            return redirect(url_for(
                "edit_location", location_id=location_id
            ))

        # Continue your existing UPDATE code here

    connection.close()

    return render_template("edit_location.html")



# DELETE LOCATION
@app.route("/locations/delete/<int:location_id>", methods=["POST"])
@admin_required
def delete_location(location_id):
    connection = get_database_connection()

    connection.execute("""
        DELETE FROM locations WHERE id = ?
    """, (location_id,))

    connection.commit()
    connection.close()

    flash("Location deleted successfully!")
    return redirect(url_for("locations"))

# ==========================================
# EMERGENCY REPORT MANAGEMENT
# ==========================================

# VIEW AND SEARCH REPORTS
@app.route("/reports")
@admin_required
def reports():
    search = request.args.get("search", "").strip()

    connection = get_database_connection()

    report_list = connection.execute("""
        SELECT id, report_type, description, status, created_at
        FROM emergency_reports
        WHERE report_type LIKE ? OR description LIKE ?
        ORDER BY id DESC
    """, (f"%{search}%", f"%{search}%")).fetchall()

    connection.close()

    return render_template(
        "reports.html",
        reports=report_list,
        search=search
    )


# ADD EMERGENCY REPORT


@app.route("/reports/add", methods=["POST"])
@admin_required
def add_report():
    report_type = request.form.get("report_type", "").strip()
    description = request.form.get("description", "").strip()

    allowed_types = [
        "Medical Emergency",
        "Crowd Incident",
        "Missing Person",
        "Water Assistance",
        "Food Assistance",
        "Police Assistance"
    ]

    if report_type not in allowed_types:
        flash("Please select a valid emergency type.")
        return redirect(url_for("reports"))

    connection = get_database_connection()

    connection.execute("""
        INSERT INTO emergency_reports
        (report_type, description, status)
        VALUES (?, ?, 'Pending')
    """, (report_type, description))

    connection.commit()
    connection.close()

    flash("Emergency report submitted successfully!")
    return redirect(url_for("reports"))



# UPDATE REPORT STATUS
@app.route("/reports/update/<int:report_id>", methods=["POST"])
@admin_required
def update_report(report_id):
    status = request.form.get("status", "").strip()

    allowed_statuses = ["Pending", "In Progress", "Resolved"]

    if status not in allowed_statuses:
        flash("Invalid report status.")
        return redirect(url_for("reports"))

    connection = get_database_connection()

    connection.execute("""
        UPDATE emergency_reports
        SET status = ?
        WHERE id = ?
    """, (status, report_id))

    connection.commit()
    connection.close()

    flash("Emergency report status updated!")
    return redirect(url_for("reports"))


# ==========================================
# STAFF MANAGEMENT
# ==========================================

# VIEW AND SEARCH STAFF
@app.route("/staff")
@admin_required
def staff():
    search = request.args.get("search", "").strip()

    connection = get_database_connection()

    staff_list = connection.execute("""
        SELECT id, name, role, phone
        FROM staff
        WHERE name LIKE ? OR role LIKE ? OR phone LIKE ?
        ORDER BY id DESC
    """, (
        f"%{search}%",
        f"%{search}%",
        f"%{search}%"
    )).fetchall()

    connection.close()

    return render_template(
        "staff.html",
        staff_list=staff_list,
        search=search
    )


# ADD STAFF
@app.route("/staff/add", methods=["POST"])
@admin_required
def add_staff():
    name = request.form.get("name", "").strip()
    role = request.form.get("role", "").strip()
    phone = request.form.get("phone", "").strip()

    allowed_roles = [
        "Police Officer",
        "Medical Staff",
        "Security Personnel",
        "Volunteer"
    ]

    if not name or role not in allowed_roles:
        flash("Please enter a name and select a valid staff role.")
        return redirect(url_for("staff"))

    connection = get_database_connection()

    connection.execute("""
        INSERT INTO staff (name, role, phone)
        VALUES (?, ?, ?)
    """, (name, role, phone or None))

    connection.commit()
    connection.close()

    flash("Staff member added successfully!")
    return redirect(url_for("staff"))


# EDIT STAFF
@app.route("/staff/edit/<int:staff_id>", methods=["GET", "POST"])
@admin_required
def edit_staff(staff_id):
    connection = get_database_connection()

    member = connection.execute("""
        SELECT * FROM staff WHERE id = ?
    """, (staff_id,)).fetchone()

    if member is None:
        connection.close()
        flash("Staff member not found.")
        return redirect(url_for("staff"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        role = request.form.get("role", "").strip()
        phone = request.form.get("phone", "").strip()

        allowed_roles = [
            "Police Officer",
            "Medical Staff",
            "Security Personnel",
            "Volunteer"
        ]

        if not name or role not in allowed_roles:
            flash("Please enter a name and select a valid role.")
            connection.close()
            return redirect(url_for(
                "edit_staff", staff_id=staff_id
            ))

        connection.execute("""
            UPDATE staff
            SET name = ?, role = ?, phone = ?
            WHERE id = ?
        """, (name, role, phone or None, staff_id))

        connection.commit()
        connection.close()

        flash("Staff details updated successfully!")
        return redirect(url_for("staff"))

    connection.close()

    return render_template(
        "edit_staff.html",
        member=member
    )


# DELETE STAFF
@app.route("/staff/delete/<int:staff_id>", methods=["POST"])
@admin_required
def delete_staff(staff_id):
    connection = get_database_connection()

    connection.execute("""
        DELETE FROM staff WHERE id = ?
    """, (staff_id,))

    connection.commit()
    connection.close()

    flash("Staff member deleted successfully!")
    return redirect(url_for("staff"))

# ==========================================
# EMERGENCY NAVIGATION MAP
# ==========================================

from flask import Flask, render_template, request



@app.route("/map")
def emergency_map():

    event_id = session.get("public_event_id")

    if not event_id:
        return redirect(url_for("public_access"))

    connection = get_database_connection()

    category = request.args.get("category", "").lower()

    query = """
        SELECT id, name, category, latitude, longitude
        FROM locations
        WHERE latitude IS NOT NULL
        AND longitude IS NOT NULL
        AND event_id = ?
    """

    params = [event_id]

    if category == "medical":
        query += " AND LOWER(category) LIKE '%medical%'"

    elif category == "police":
        query += " AND LOWER(category) LIKE '%police%'"

    elif category == "water_food":
        query += """ AND (
            LOWER(category) LIKE '%water%'
            OR LOWER(category) LIKE '%food%'
        )"""

    elif category == "exit":
        query += " AND LOWER(category) LIKE '%exit%'"

    query += " ORDER BY id DESC"

    locations = connection.execute(query, params).fetchall()

    locations = [dict(location) for location in locations]

    connection.close()

    return render_template("map.html", locations=locations)


    
# ==========================================
# SERVICE WORKER - OFFLINE SUPPORT
# ==========================================


@app.route("/service-worker.js")
def service_worker():
    response = send_from_directory(
        app.static_folder,
        "service-worker.js",
        mimetype="application/javascript"
    )

    response.headers["Service-Worker-Allowed"] = "/"
    response.headers["Cache-Control"] = "no-cache"

    return response


# ==========================================
# EVENT MANAGEMENT
# ==========================================

@app.route("/events")
@admin_required
def events():
    connection = get_database_connection()

    event_list = connection.execute("""
        SELECT * FROM events
        ORDER BY id DESC
    """).fetchall()

    connection.close()

    return render_template(
        "events.html",
        events=event_list
    )

import secrets

@app.route("/events/add", methods=["POST"])
@admin_required
def add_event():

    event_name = request.form.get("event_name", "").strip()
    location = request.form.get("location", "").strip()
    event_date = request.form.get("event_date", "").strip()

    if not event_name:
        flash("Event name is required.")
        return redirect(url_for("events"))

    connection = get_database_connection()

    access_code = "CS-" + secrets.token_hex(3).upper()

    connection.execute("""
        INSERT INTO events
        (event_name, location, event_date, access_code, created_by)
        VALUES (?, ?, ?, ?, ?)
    """, (
        event_name,
        location,
        event_date,
        access_code,
        session["admin_id"]
    ))

    connection.commit()
    connection.close()

    flash("Meeting created successfully! Access Code: " + access_code)

    return redirect(url_for("events"))

@app.route("/meeting-analytics")
def meeting_analytics():

    if not session.get("creator_id"):
        flash("Please login first.")
        return redirect(url_for("creator_login"))

    conn = get_database_connection()

    meeting = conn.execute("""
        SELECT id, event_name, location, event_date
        FROM events
        WHERE creator_id = ?
    """, (session["creator_id"],)).fetchone()

    if not meeting:
        conn.close()
        flash("No meeting found.")
        return redirect(url_for("creator_dashboard"))

    event_id = meeting["id"]

    total_locations = conn.execute("""
        SELECT COUNT(*) FROM locations
        WHERE event_id = ?
    """, (event_id,)).fetchone()[0]

    medical_count = conn.execute("""
        SELECT COUNT(*) FROM locations
        WHERE event_id = ?
        AND LOWER(category) LIKE '%medical%'
    """, (event_id,)).fetchone()[0]

    police_count = conn.execute("""
        SELECT COUNT(*) FROM locations
        WHERE event_id = ?
        AND LOWER(category) LIKE '%police%'
    """, (event_id,)).fetchone()[0]

    food_water_count = conn.execute("""
        SELECT COUNT(*) FROM locations
        WHERE event_id = ?
        AND (
            LOWER(category) LIKE '%food%'
            OR LOWER(category) LIKE '%water%'
        )
    """, (event_id,)).fetchone()[0]

    exit_count = conn.execute("""
        SELECT COUNT(*) FROM locations
        WHERE event_id = ?
        AND LOWER(category) LIKE '%exit%'
    """, (event_id,)).fetchone()[0]

    total_reports = conn.execute("""
        SELECT COUNT(*) FROM emergency_reports
        WHERE event_id = ?
    """, (event_id,)).fetchone()[0]

    pending_reports = conn.execute("""
        SELECT COUNT(*) FROM emergency_reports
        WHERE event_id = ? AND status = 'Pending'
    """, (event_id,)).fetchone()[0]

    conn.close()

    return render_template(
        "meeting_analytics.html",
        meeting=meeting,
        total_locations=total_locations,
        medical_count=medical_count,
        police_count=police_count,
        food_water_count=food_water_count,
        exit_count=exit_count,
        total_reports=total_reports,
        pending_reports=pending_reports
    )



# ==========================================
# ADMINISTRATOR AUTHENTICATION
# ==========================================

@app.route("/admin-login", methods=["GET", "POST"])
def admin_login():

    if session.get("admin_id"):
        return redirect(url_for("management"))

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        connection = get_database_connection()

        admin = connection.execute("""
            SELECT * FROM admin_users
            WHERE username = ?
        """, (username,)).fetchone()

        connection.close()

        if admin and check_password_hash(
            admin["password_hash"], password
        ):

            session.clear()
            session["admin_id"] = admin["id"]
            session["admin_username"] = admin["username"]

            flash("Welcome Administrator!")

            return redirect(url_for("management"))

        flash("Invalid username or password.")

    return render_template("admin_login.html")



# ==========================================
# ADMINISTRATOR LOGOUT
# ==========================================

@app.route('/admin-logout')
def admin_logout():
    session.clear()
    return redirect(url_for('admin_login'))

# ==========================================
# MEETING CREATOR SELF REGISTRATION
# ==========================================

@app.route("/creator-register", methods=["GET", "POST"])
def creator_register():

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        event_name = request.form.get("event_name", "").strip()
        location = request.form.get("location", "").strip()
        event_date = request.form.get("event_date", "").strip()

        if not all([username, password, event_name, location, event_date]):
            flash("Please fill in all fields.")
            return redirect(url_for("creator_register"))

        if len(password) < 6:
            flash("Password must contain at least 6 characters.")
            return redirect(url_for("creator_register"))

        password_hash = generate_password_hash(password)

        connection = get_database_connection()

        try:
            connection.execute("BEGIN")

            # Create creator account
            cursor = connection.execute("""
                INSERT INTO meeting_creators
                (username, password_hash)
                VALUES (?, ?)
            """, (username, password_hash))

            creator_id = cursor.lastrowid

            # Generate meeting access code
            access_code = "CS-" + secrets.token_hex(3).upper()

            # Create one meeting for this creator
            connection.execute("""
                INSERT INTO events
                (event_name, location, event_date, access_code, creator_id)
                VALUES (?, ?, ?, ?, ?)
            """, (
                event_name,
                location,
                event_date,
                access_code,
                creator_id
            ))

            connection.commit()
            session["creator_id"] = creator_id
            session["creator_username"] = username

            flash("Account created successfully!")
            return redirect(url_for("creator_dashboard"))

        except sqlite3.IntegrityError:

            connection.rollback()
            flash("This username already exists. Please choose another.")

        except Exception as error:

            connection.rollback()
            print("Registration Error:", error)
            flash("Registration failed. Please check the server terminal.")

        finally:
            connection.close()

        return redirect(url_for("creator_register"))

    return render_template("creator_register.html")


@app.route("/creator-login", methods=["GET", "POST"])
def creator_login():

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        connection = get_database_connection()

        creator = connection.execute("""
            SELECT * FROM meeting_creators
            WHERE username = ?
        """, (username,)).fetchone()

        connection.close()

        if creator and check_password_hash(
            creator["password_hash"], password
        ):

            session["creator_id"] = creator["id"]
            session["creator_username"] = creator["username"]

            return redirect(url_for("creator_dashboard"))

        flash("Invalid username or password.")
        return redirect(url_for("creator_login"))

    return render_template("creator_login.html")

@app.route("/creator-dashboard")
def creator_dashboard():

    if not session.get("creator_id"):
        flash("Please login first.")
        return redirect(url_for("creator_login"))

    connection = get_database_connection()

    meeting = connection.execute("""
        SELECT * FROM events
        WHERE creator_id = ?
    """, (session["creator_id"],)).fetchone()

    connection.close()

    if not meeting:
        flash("No meeting found for this account.")
        return redirect(url_for("creator_login"))

    return render_template(
        "creator_dashboard.html",
        meeting=meeting
    )


@app.route("/creator-logout")
def creator_logout():

    session.pop("creator_id", None)
    session.pop("creator_username", None)

    flash("You have logged out successfully.")

    return redirect(url_for("creator_login"))

# ==========================================
# WELCOME PAGE TEST
# ==========================================

@app.route("/welcome-test")
def welcome_test():
    html = render_template("index.html")

    print("\n===== WELCOME PAGE TEST =====")
    print("HTML length:", len(html))
    print("HTML starts with:", repr(html[:200]))
    print("=============================\n")

    return html, 200, {
        "Content-Type": "text/html; charset=utf-8"
    }


# ==========================================
# TEMPLATE DIAGNOSTIC
# ==========================================

@app.route("/template-check")
def template_check():
    template_path = os.path.join(
        app.template_folder,
        "index.html"
    )

    if not os.path.exists(template_path):
        return "ERROR: index.html NOT FOUND", 404

    with open(template_path, "r", encoding="utf-8") as file:
        content = file.read()

    return f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Template Diagnostic</title>
    </head>
    <body>
        <h1>Template Diagnostic</h1>
        <p>Template folder: {app.template_folder}</p>
        <p>File path: {template_path}</p>
        <p>File exists: YES</p>
        <p>File size: {os.path.getsize(template_path)} bytes</p>
        <p>HTML content length: {len(content)}</p>
        <hr>
        <pre>{content[:500]}</pre>
    </body>
    </html>
    """


# ==========================================
# RENDERING TEST
# ==========================================

@app.route("/render-test")
def render_test():
    return render_template_string("""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Rendering Test</title>
    </head>
    <body style="background:#e0f2fe; padding:50px;">
        <h1 style="color:blue;">
            CROWDSAFE TEMPLATE TEST
        </h1>
        <p>Flask template rendering is working!</p>
    </body>
    </html>
    """)


# ==========================================
# RUN CROWD SAFE APPLICATION
# ==========================================

def add_event_access_columns():

    connection = get_database_connection()

    existing_columns = [
        row["name"]
        for row in connection.execute(
            "PRAGMA table_info(events)"
        ).fetchall()
    ]

    if "access_code" not in existing_columns:
        connection.execute(
            "ALTER TABLE events ADD COLUMN access_code TEXT"
        )

    if "created_by" not in existing_columns:
        connection.execute(
            "ALTER TABLE events ADD COLUMN created_by INTEGER"
        )

    connection.commit()
    connection.close()

    print("CrowdSafe event database updated successfully!")



@app.route("/public-access", methods=["GET", "POST"])
def public_access():

    if request.method == "POST":

        access_code = request.form.get(
            "access_code", ""
        ).strip().upper()

        connection = get_database_connection()

        try:
            meeting = connection.execute("""
                SELECT id FROM events
                WHERE UPPER(access_code) = ?
            """, (access_code,)).fetchone()

        finally:
            connection.close()

        if meeting:

            session["public_event_id"] = meeting["id"]

            return redirect(url_for("public_meeting"))

        flash("Invalid Meeting Access Code!", "error")

    return render_template("public_access.html")


@app.route("/public-meeting")
def public_meeting():

    event_id = session.get("public_event_id")

    if not event_id:
        return redirect(url_for("public_access"))

    connection = get_database_connection()

    meeting = connection.execute("""
        SELECT * FROM events WHERE id = ?
    """, (event_id,)).fetchone()

    connection.close()

    if not meeting:
        session.pop("public_event_id", None)
        return redirect(url_for("public_access"))

    return render_template(
        "public_meeting.html",
        meeting=meeting
    )

@app.route("/public-medical")
def public_medical():

    event_id = session.get("public_event_id")

    if not event_id:
        return redirect(url_for("public_access"))

    connection = get_database_connection()

    medical_locations = connection.execute("""
        SELECT * FROM locations
        WHERE category LIKE '%Medical%'
        AND event_id = ?
    """, (event_id,)).fetchall()

    connection.close()

    return render_template(
        "public_medical.html",
        medical_locations=medical_locations
    )

@app.route("/public-report", methods=["GET", "POST"])
def public_report():

    event_id = session.get("public_event_id")

    if not event_id:
        return redirect(url_for("public_access"))

    if request.method == "POST":

        report_type = request.form.get(
            "report_type", ""
        ).strip()

        description = request.form.get(
            "description", ""
        ).strip()

        if not report_type or not description:
            flash("Please fill in all fields.", "error")
            return redirect(url_for("public_report"))

        connection = get_database_connection()

        try:
            connection.execute("""
                INSERT INTO emergency_reports
                (report_type, description, status, event_id)
                VALUES (?, ?, 'Pending', ?)
            """, (report_type, description, event_id))

            connection.commit()

        finally:
            connection.close()

        flash(
            "Emergency report submitted successfully!",
            "success"
        )

        return redirect(url_for("public_report"))

    return render_template("public_report.html")




@app.route("/public-assistance")
def public_assistance():

    event_id = session.get("public_event_id")

    if not event_id:
        return redirect(url_for("public_access"))

    connection = get_database_connection()

    assistance_locations = connection.execute("""
        SELECT * FROM locations
        WHERE (
            LOWER(category) LIKE '%water%'
            OR LOWER(category) LIKE '%food%'
        )
        AND event_id = ?
    """, (event_id,)).fetchall()

    connection.close()

    return render_template(
        "public_assistance.html",
        assistance_locations=assistance_locations
    )


@app.route("/public-contacts")
def public_contacts():

    event_id = session.get("public_event_id")

    if not event_id:
        return redirect(url_for("public_access"))

    return render_template("public_contacts.html")
    @app.route("/creator-register", methods=["GET", "POST"])
    def creator_register():
        if request.method == "POST":
             username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        event_name = request.form.get("event_name", "").strip()
        location = request.form.get("location", "").strip()
        event_date = request.form.get("event_date", "")

        if not username or not password or not event_name:
            return render_template(
                "creator_register.html",
                error="Please fill all required fields."
            )

        if len(password) < 6:
            return render_template(
                "creator_register.html",
                error="Password must contain at least 6 characters."
            )

        connection = sqlite3.connect("crowdsafe.db")

        try:
            password_hash = generate_password_hash(password)
            access_code = secrets.token_hex(3).upper()

            cursor = connection.execute("""
                INSERT INTO meeting_creators
                (username, password_hash)
                VALUES (?, ?)
            """, (username, password_hash))

            creator_id = cursor.lastrowid

            connection.execute("""
                INSERT INTO events
                (event_name, location, event_date, access_code, creator_id)
                VALUES (?, ?, ?, ?, ?)
            """, (
                event_name,
                location,
                event_date,
                access_code,
                creator_id
            ))

            connection.commit()

            return render_template(
                "creator_register.html",
                success="Account created successfully! Please login."
            )

        except sqlite3.IntegrityError:
            connection.rollback()

            return render_template(
                "creator_register.html",
                error="Username already exists. Choose another username."
            )

        finally:
            connection.close()

    return render_template("creator_register.html")

if __name__ == "__main__":

    app.run(debug=True)
