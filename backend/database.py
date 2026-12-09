import sqlite3
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "phytoguard.db"


def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_database():
    with get_connection() as connection:
        connection.execute("""CREATE TABLE IF NOT EXISTS sensor_readings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            moisture INTEGER, light INTEGER, ir INTEGER
        )""")
        connection.execute("""CREATE TABLE IF NOT EXISTS plant_profiles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            species TEXT DEFAULT '',
            location TEXT DEFAULT '',
            moisture_min REAL, moisture_max REAL,
            light_min REAL, light_max REAL,
            temperature_min REAL, temperature_max REAL,
            humidity_min REAL, humidity_max REAL,
            notes TEXT DEFAULT '',
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
        )""")
        connection.execute("""CREATE TABLE IF NOT EXISTS care_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plant_id INTEGER,
            event_type TEXT NOT NULL,
            notes TEXT DEFAULT '',
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(plant_id) REFERENCES plant_profiles(id)
        )""")
        connection.execute("""CREATE TABLE IF NOT EXISTS ai_assessments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            plant_id INTEGER,
            assessment_type TEXT NOT NULL,
            result TEXT NOT NULL,
            timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(plant_id) REFERENCES plant_profiles(id)
        )""")


def save_reading(moisture=None, light=None, ir=None, timestamp=None):
    timestamp = timestamp or datetime.now(ZoneInfo("Asia/Kolkata")).isoformat(timespec="seconds")
    with get_connection() as connection:
        connection.execute(
            "INSERT INTO sensor_readings (timestamp, moisture, light, ir) VALUES (?, ?, ?, ?)",
            (timestamp, moisture, light, ir),
        )


def get_latest_readings(limit=50):
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT * FROM sensor_readings ORDER BY datetime(timestamp) DESC, id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [tuple(row) for row in rows]


def get_all_readings(limit=100000):
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT * FROM sensor_readings ORDER BY datetime(timestamp) ASC, id ASC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def save_plant_profile(profile):
    fields = (
        "name", "species", "location", "moisture_min", "moisture_max",
        "light_min", "light_max", "temperature_min", "temperature_max",
        "humidity_min", "humidity_max", "notes",
    )
    values = [profile.get(field) for field in fields]
    with get_connection() as connection:
        connection.execute(
            f"INSERT INTO plant_profiles ({','.join(fields)}) VALUES ({','.join('?' for _ in fields)})",
            values,
        )


def update_plant_profile(plant_id, profile):
    fields = (
        "name", "species", "location", "moisture_min", "moisture_max",
        "light_min", "light_max", "temperature_min", "temperature_max",
        "humidity_min", "humidity_max", "notes",
    )
    with get_connection() as connection:
        connection.execute(
            f"UPDATE plant_profiles SET {','.join(field + '=?' for field in fields)}, updated_at=CURRENT_TIMESTAMP WHERE id=?",
            [profile.get(field) for field in fields] + [plant_id],
        )


def get_plant_profiles():
    with get_connection() as connection:
        rows = connection.execute("SELECT * FROM plant_profiles ORDER BY name COLLATE NOCASE").fetchall()
    return [dict(row) for row in rows]


def get_plant_profile(plant_id):
    with get_connection() as connection:
        row = connection.execute("SELECT * FROM plant_profiles WHERE id=?", (plant_id,)).fetchone()
    return dict(row) if row else None


def log_care_event(plant_id, event_type, notes=""):
    with get_connection() as connection:
        connection.execute(
            "INSERT INTO care_events (plant_id, event_type, notes) VALUES (?, ?, ?)",
            (plant_id, event_type, notes),
        )


def get_care_events(plant_id=None, limit=100):
    query = "SELECT * FROM care_events"
    params = []
    if plant_id is not None:
        query += " WHERE plant_id=?"
        params.append(plant_id)
    query += " ORDER BY datetime(timestamp) DESC, id DESC LIMIT ?"
    params.append(limit)
    with get_connection() as connection:
        rows = connection.execute(query, params).fetchall()
    return [dict(row) for row in rows]


def save_ai_assessment(plant_id, assessment_type, result):
    with get_connection() as connection:
        connection.execute(
            "INSERT INTO ai_assessments (plant_id, assessment_type, result) VALUES (?, ?, ?)",
            (plant_id, assessment_type, result),
        )


def get_ai_assessments(plant_id=None, assessment_type=None, limit=50):
    query = "SELECT * FROM ai_assessments WHERE 1=1"
    params = []
    if plant_id is not None:
        query += " AND plant_id=?"
        params.append(plant_id)
    if assessment_type is not None:
        query += " AND assessment_type=?"
        params.append(assessment_type)
    query += " ORDER BY datetime(timestamp) DESC, id DESC LIMIT ?"
    params.append(limit)
    with get_connection() as connection:
        rows = connection.execute(query, params).fetchall()
    return [dict(row) for row in rows]


def get_readings_between(start_timestamp, end_timestamp):
    with get_connection() as connection:
        rows = connection.execute(
            """SELECT * FROM sensor_readings
               WHERE timestamp >= ? AND timestamp <= ?
               ORDER BY datetime(timestamp) ASC, id ASC""",
            (start_timestamp, end_timestamp),
        ).fetchall()
    return [dict(row) for row in rows]


def initialize_hardware_tables():
    with get_connection() as connection:
        connection.execute("""CREATE TABLE IF NOT EXISTS hardware_state (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            arduino_connected INTEGER NOT NULL DEFAULT 0,
            pump_connected INTEGER,
            mode TEXT DEFAULT 'UNKNOWN',
            pump_status TEXT DEFAULT 'UNKNOWN',
            auto_enabled INTEGER NOT NULL DEFAULT 0,
            moisture_raw INTEGER,
            last_seen TEXT,
            updated_at TEXT
        )""")
        connection.execute("""CREATE TABLE IF NOT EXISTS hardware_commands (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            command TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'PENDING',
            result TEXT DEFAULT '',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP
        )""")
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(hardware_state)").fetchall()}
        connection.execute("INSERT OR IGNORE INTO hardware_state (id) VALUES (1)")


def update_hardware_state(**fields):
    allowed = {
        "arduino_connected", "pump_connected", "mode", "pump_status",
        "auto_enabled",
        "moisture_raw", "last_seen",
    }
    updates = {key: value for key, value in fields.items() if key in allowed}
    if not updates:
        return
    initialize_hardware_tables()
    with get_connection() as connection:
        assignments = ", ".join(f"{key}=?" for key in updates)
        connection.execute(
            f"UPDATE hardware_state SET {assignments}, updated_at=CURRENT_TIMESTAMP WHERE id=1",
            list(updates.values()),
        )


def get_hardware_state():
    initialize_hardware_tables()
    with get_connection() as connection:
        row = connection.execute("SELECT * FROM hardware_state WHERE id=1").fetchone()
    result = dict(row) if row else {}
    for key in ("arduino_connected", "pump_connected", "auto_enabled"):
        if result.get(key) is not None:
            result[key] = bool(result[key])
    
    last_seen = result.get("last_seen")
    if result.get("arduino_connected") and last_seen:
        try:
            seen_at = datetime.fromisoformat(last_seen)
            if seen_at.tzinfo is None:
                seen_at = seen_at.replace(tzinfo=ZoneInfo("Asia/Kolkata"))
            age_seconds = (datetime.now(ZoneInfo("Asia/Kolkata")) - seen_at).total_seconds()
            if age_seconds > 10:
                result["arduino_connected"] = False
                result["pump_connected"] = None
        except (TypeError, ValueError):
            result["arduino_connected"] = False
            result["pump_connected"] = None
    return result


def enqueue_hardware_command(command):
    allowed_exact = {"MODE:COLLECTION", "MODE:CARE", "STOP", "AUTO:OFF"}
    valid = command in allowed_exact
    if command.startswith("PUMP:"):
        try:
            duration = int(command.split(":", 1)[1])
            valid = 1 <= duration <= 3000
        except (ValueError, IndexError):
            valid = False
    elif command.startswith("AUTO:ON:"):
        try:
            threshold = int(command.split(":", 2)[2])
            valid = 1 <= threshold <= 989
        except (ValueError, IndexError):
            valid = False
    if not valid:
        raise ValueError("Unsupported or invalid hardware command")
    initialize_hardware_tables()
    with get_connection() as connection:
        cursor = connection.execute(
            "INSERT INTO hardware_commands (command, status) VALUES (?, 'PENDING')",
            (command,),
        )
        return cursor.lastrowid


def claim_hardware_commands(limit=5):
    initialize_hardware_tables()
    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        
        connection.execute(
            "UPDATE hardware_commands SET status='EXPIRED', result='Command expired before reaching Arduino', updated_at=CURRENT_TIMESTAMP "
            "WHERE status IN ('PENDING','PROCESSING') AND datetime(created_at) < datetime('now', '-15 seconds')"
        )
        rows = connection.execute(
            "SELECT id, command FROM hardware_commands WHERE status='PENDING' ORDER BY id LIMIT ?",
            (limit,),
        ).fetchall()
        ids = [row["id"] for row in rows]
        if ids:
            placeholders = ",".join("?" for _ in ids)
            connection.execute(
                f"UPDATE hardware_commands SET status='PROCESSING', updated_at=CURRENT_TIMESTAMP WHERE id IN ({placeholders})",
                ids,
            )
    return [dict(row) for row in rows]


def finish_hardware_command(command_id, status, result=""):
    with get_connection() as connection:
        connection.execute(
            "UPDATE hardware_commands SET status=?, result=?, updated_at=CURRENT_TIMESTAMP WHERE id=?",
            (status, str(result)[:500], command_id),
        )


def get_recent_hardware_commands(limit=8):
    initialize_hardware_tables()
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT * FROM hardware_commands ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(row) for row in rows]

