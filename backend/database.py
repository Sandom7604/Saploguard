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
            moisture INTEGER, light INTEGER, ir INTEGER, plant_id INTEGER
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
            watering_threshold_percent REAL DEFAULT 30,
            watering_temp_min REAL, watering_temp_max REAL,
            watering_threshold_cold REAL, watering_threshold_hot REAL,
            watering_modifier_max REAL DEFAULT 1.25,
            selected_csv TEXT DEFAULT '',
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
        columns = {row[1] for row in connection.execute("PRAGMA table_info(plant_profiles)")}
        for name, definition in {
            "watering_threshold_percent": "REAL DEFAULT 30", "watering_temp_min": "REAL",
            "watering_temp_max": "REAL", "watering_threshold_cold": "REAL",
            "watering_threshold_hot": "REAL", "watering_modifier_max": "REAL DEFAULT 1.25",
            "selected_csv": "TEXT DEFAULT ''",
        }.items():
            if name not in columns:
                connection.execute(f"ALTER TABLE plant_profiles ADD COLUMN {name} {definition}")
        reading_columns={row[1] for row in connection.execute("PRAGMA table_info(sensor_readings)")}
        if "plant_id" not in reading_columns:
            connection.execute("ALTER TABLE sensor_readings ADD COLUMN plant_id INTEGER")
        connection.execute("CREATE INDEX IF NOT EXISTS idx_sensor_readings_plant_id_id ON sensor_readings(plant_id,id)")
        connection.execute("CREATE TABLE IF NOT EXISTS app_state (key TEXT PRIMARY KEY, value TEXT)")
        connection.execute("""CREATE TABLE IF NOT EXISTS ml_watering_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT, plant_id INTEGER, timestamp TEXT DEFAULT CURRENT_TIMESTAMP, reading_timestamp TEXT,
            depletion_rate REAL, hours_to_threshold REAL, temperature REAL, humidity REAL,
            suggested_threshold REAL, applied_threshold REAL, water_factor REAL, decision TEXT,
            FOREIGN KEY(plant_id) REFERENCES plant_profiles(id))""")
        ml_columns={row[1] for row in connection.execute("PRAGMA table_info(ml_watering_logs)")}
        if "reading_timestamp" not in ml_columns:
            connection.execute("ALTER TABLE ml_watering_logs ADD COLUMN reading_timestamp TEXT")
        connection.execute("""CREATE TABLE IF NOT EXISTS crop_snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT, plant_id INTEGER NOT NULL,
            timestamp TEXT DEFAULT CURRENT_TIMESTAMP, image_path TEXT NOT NULL,
            sensor_snapshot TEXT NOT NULL, weather_snapshot TEXT NOT NULL,
            assessment TEXT NOT NULL, severity TEXT NOT NULL DEFAULT 'none',
            alert_action TEXT NOT NULL DEFAULT 'none',
            FOREIGN KEY(plant_id) REFERENCES plant_profiles(id))""")
        connection.execute("""CREATE TABLE IF NOT EXISTS crop_alerts (
            id INTEGER PRIMARY KEY AUTOINCREMENT, snapshot_id INTEGER NOT NULL,
            plant_id INTEGER NOT NULL, timestamp TEXT DEFAULT CURRENT_TIMESTAMP,
            severity TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'active',
            summary TEXT NOT NULL, action TEXT NOT NULL DEFAULT 'dashboard_flag',
            hardware_command_id INTEGER, acknowledged_at TEXT,
            FOREIGN KEY(snapshot_id) REFERENCES crop_snapshots(id),
            FOREIGN KEY(plant_id) REFERENCES plant_profiles(id))""")
        connection.execute("""CREATE TABLE IF NOT EXISTS watering_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT, plant_id INTEGER, timestamp TEXT DEFAULT CURRENT_TIMESTAMP,
            status TEXT NOT NULL, duration_ms INTEGER DEFAULT 0, event_source TEXT NOT NULL,
            safeguard_result TEXT DEFAULT '', FOREIGN KEY(plant_id) REFERENCES plant_profiles(id))""")
        connection.execute("""CREATE TABLE IF NOT EXISTS anomaly_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT, plant_id INTEGER, timestamp TEXT NOT NULL,
            sensor TEXT NOT NULL, kind TEXT NOT NULL, message TEXT NOT NULL,
            UNIQUE(timestamp,sensor,kind))""")


def get_active_plant_id():
    with get_connection() as connection:
        row=connection.execute("SELECT value FROM app_state WHERE key='active_plant_id'").fetchone()
    try: return int(row[0]) if row and row[0] else None
    except (TypeError,ValueError): return None


def set_active_plant_id(plant_id):
    with get_connection() as connection:
        connection.execute("INSERT INTO app_state (key,value) VALUES ('active_plant_id',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(str(plant_id) if plant_id else '',))


def save_reading(moisture=None, light=None, ir=None, timestamp=None, plant_id=None):
    timestamp = timestamp or datetime.now(ZoneInfo("Asia/Kolkata")).isoformat(timespec="seconds")
    with get_connection() as connection:
        connection.execute(
            "INSERT INTO sensor_readings (timestamp, moisture, light, ir, plant_id) VALUES (?, ?, ?, ?, ?)",
            (timestamp, moisture, light, ir, plant_id if plant_id is not None else get_active_plant_id()),
        )


def get_latest_readings(limit=50, plant_id=None):
    with get_connection() as connection:
        if plant_id is None:
            rows = connection.execute("SELECT * FROM sensor_readings ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        else:
            rows = connection.execute("SELECT * FROM sensor_readings WHERE plant_id=? ORDER BY id DESC LIMIT ?", (plant_id,limit)).fetchall()
    return [tuple(row) for row in rows]


def get_readings_after(after_id, limit=500, plant_id=None):
    with get_connection() as connection:
        if plant_id is None:
            rows = connection.execute(
                "SELECT * FROM sensor_readings WHERE id>? ORDER BY id ASC LIMIT ?",
                (after_id, limit),
            ).fetchall()
        else:
            rows = connection.execute(
                "SELECT * FROM sensor_readings WHERE plant_id=? AND id>? ORDER BY id ASC LIMIT ?",
                (plant_id, after_id, limit),
            ).fetchall()
    return [tuple(row) for row in rows]


def get_all_readings(limit=100000, plant_id=None):
    with get_connection() as connection:
        if plant_id is None:
            rows = connection.execute("SELECT * FROM sensor_readings ORDER BY datetime(timestamp) ASC, id ASC LIMIT ?", (limit,)).fetchall()
        else:
            rows = connection.execute("SELECT * FROM sensor_readings WHERE plant_id=? ORDER BY datetime(timestamp) ASC, id ASC LIMIT ?", (plant_id,limit)).fetchall()
    return [dict(row) for row in rows]


def save_plant_profile(profile):
    fields = (
        "name", "species", "location", "moisture_min", "moisture_max",
        "light_min", "light_max", "temperature_min", "temperature_max",
        "humidity_min", "humidity_max", "notes",
        "watering_threshold_percent", "watering_temp_min", "watering_temp_max",
        "watering_threshold_cold", "watering_threshold_hot", "watering_modifier_max",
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
        "watering_threshold_percent", "watering_temp_min", "watering_temp_max",
        "watering_threshold_cold", "watering_threshold_hot", "watering_modifier_max",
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


def save_crop_snapshot(plant_id, image_path, sensor_snapshot, weather_snapshot, assessment, severity, alert_action):
    with get_connection() as connection:
        cursor = connection.execute(
            """INSERT INTO crop_snapshots
            (plant_id,image_path,sensor_snapshot,weather_snapshot,assessment,severity,alert_action)
            VALUES (?,?,?,?,?,?,?)""",
            (plant_id,image_path,sensor_snapshot,weather_snapshot,assessment,severity,alert_action),
        )
        return cursor.lastrowid


def save_crop_alert(snapshot_id, plant_id, severity, summary, action, hardware_command_id=None):
    with get_connection() as connection:
        cursor = connection.execute(
            """INSERT INTO crop_alerts
            (snapshot_id,plant_id,severity,summary,action,hardware_command_id)
            VALUES (?,?,?,?,?,?)""",
            (snapshot_id,plant_id,severity,summary,action,hardware_command_id),
        )
        return cursor.lastrowid


def get_crop_snapshots(plant_id, limit=50):
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT * FROM crop_snapshots WHERE plant_id=? ORDER BY datetime(timestamp) DESC,id DESC LIMIT ?",
            (plant_id,limit),
        ).fetchall()
    return [dict(row) for row in rows]


def delete_crop_snapshot(snapshot_id):
    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute("SELECT image_path FROM crop_snapshots WHERE id=?", (snapshot_id,)).fetchone()
        if not row:
            return None
        connection.execute("DELETE FROM crop_alerts WHERE snapshot_id=?", (snapshot_id,))
        connection.execute("DELETE FROM crop_snapshots WHERE id=?", (snapshot_id,))
        return row["image_path"]


def get_crop_alert(alert_id):
    with get_connection() as connection:
        row = connection.execute("SELECT * FROM crop_alerts WHERE id=?",(alert_id,)).fetchone()
    return dict(row) if row else None


def get_crop_alerts(plant_id=None, limit=50, active_only=False):
    query="SELECT * FROM crop_alerts WHERE 1=1"
    params=[]
    if plant_id is not None:
        query += " AND plant_id=?"
        params.append(plant_id)
    if active_only:
        query += " AND status='active'"
    query += " ORDER BY datetime(timestamp) DESC,id DESC LIMIT ?"
    params.append(limit)
    with get_connection() as connection:
        rows=connection.execute(query,params).fetchall()
    return [dict(row) for row in rows]


def acknowledge_crop_alert(alert_id):
    with get_connection() as connection:
        connection.execute(
            "UPDATE crop_alerts SET status='acknowledged',acknowledged_at=CURRENT_TIMESTAMP WHERE id=? AND status='active'",
            (alert_id,),
        )
        row=connection.execute("SELECT * FROM crop_alerts WHERE id=?",(alert_id,)).fetchone()
    return dict(row) if row else None


def save_watering_event(status, duration_ms=0, safeguard_result=""):
    status = str(status or "UNKNOWN")
    duration_ms = max(0, min(int(duration_ms or 0), 3000))
    if status in {"ON", "AUTO_ON", "FIRE_AUTO_ON"}:
        source = {"ON":"manual", "AUTO_ON":"automatic", "FIRE_AUTO_ON":"fire response"}[status]
    else:
        source = "pump stop / safeguard"
    plant_id = get_active_plant_id()
    with get_connection() as connection:
        connection.execute(
            "INSERT INTO watering_events (plant_id,status,duration_ms,event_source,safeguard_result) VALUES (?,?,?,?,?)",
            (plant_id,status,duration_ms,source,str(safeguard_result)[:300]),
        )
    if status in {"ON", "AUTO_ON"}:
        label = "Manual watering pulse" if status == "ON" else "Automatic watering pulse"
        log_care_event(plant_id,label,f"Requested {duration_ms} ms; Arduino status: {status}.")


def get_watering_events(plant_id=None, limit=200):
    query="SELECT * FROM watering_events WHERE 1=1"
    params=[]
    if plant_id is not None:
        query += " AND plant_id=?"
        params.append(plant_id)
    query += " ORDER BY datetime(timestamp) DESC,id DESC LIMIT ?"
    params.append(limit)
    with get_connection() as connection:
        rows=connection.execute(query,params).fetchall()
    return [dict(row) for row in rows]


def save_anomaly_events(anomalies, plant_id=None):
    saved=0
    with get_connection() as connection:
        for item in anomalies:
            timestamp=str(item.get("timestamp") or datetime.now(ZoneInfo("Asia/Kolkata")).isoformat(timespec="seconds"))
            cursor=connection.execute(
                "INSERT OR IGNORE INTO anomaly_events (plant_id,timestamp,sensor,kind,message) VALUES (?,?,?,?,?)",
                (plant_id,timestamp,str(item.get("sensor") or "unknown"),str(item.get("kind") or "flag"),str(item.get("message") or "Anomaly detected")),
            )
            saved += cursor.rowcount
    return saved


def get_anomaly_events(plant_id=None, limit=200):
    query="SELECT * FROM anomaly_events WHERE 1=1"
    params=[]
    if plant_id is not None:
        query += " AND plant_id=?"
        params.append(plant_id)
    query += " ORDER BY datetime(timestamp) DESC,id DESC LIMIT ?"
    params.append(limit)
    with get_connection() as connection:
        rows=connection.execute(query,params).fetchall()
    return [dict(row) for row in rows]


def get_architecture_metrics(plant_id=None):
    with get_connection() as connection:
        if plant_id is None:
            snapshots=connection.execute("SELECT COUNT(*) FROM crop_snapshots WHERE datetime(timestamp)>=datetime('now','-30 days')").fetchone()[0]
            today=connection.execute("SELECT COUNT(*) FROM crop_snapshots WHERE datetime(timestamp)>=datetime('now','-1 day')").fetchone()[0]
            watering=connection.execute("SELECT COALESCE(SUM(duration_ms),0) FROM watering_events WHERE status IN ('MAX_RUNTIME_REACHED','FIRE_CLEARED','STOP_COMMAND_RECEIVED') AND datetime(timestamp)>=datetime('now','-30 days')").fetchone()[0]
        else:
            snapshots=connection.execute("SELECT COUNT(*) FROM crop_snapshots WHERE plant_id=? AND datetime(timestamp)>=datetime('now','-30 days')",(plant_id,)).fetchone()[0]
            today=connection.execute("SELECT COUNT(*) FROM crop_snapshots WHERE plant_id=? AND datetime(timestamp)>=datetime('now','-1 day')",(plant_id,)).fetchone()[0]
            watering=connection.execute("SELECT COALESCE(SUM(duration_ms),0) FROM watering_events WHERE plant_id=? AND status IN ('MAX_RUNTIME_REACHED','FIRE_CLEARED','STOP_COMMAND_RECEIVED') AND datetime(timestamp)>=datetime('now','-30 days')",(plant_id,)).fetchone()[0]
    return {"snapshots_last_30_days":int(snapshots),"snapshots_last_day":int(today),
            "recorded_pump_runtime_ms_last_30_days":int(watering),"planned_snapshots_per_day":4}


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
            auto_status TEXT DEFAULT 'UNKNOWN',
            moisture_raw INTEGER,
            buzzer_status TEXT DEFAULT 'UNKNOWN',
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
        if "buzzer_status" not in columns:
            connection.execute("ALTER TABLE hardware_state ADD COLUMN buzzer_status TEXT DEFAULT 'UNKNOWN'")
        if "auto_status" not in columns:
            connection.execute("ALTER TABLE hardware_state ADD COLUMN auto_status TEXT DEFAULT 'UNKNOWN'")
        connection.execute("INSERT OR IGNORE INTO hardware_state (id) VALUES (1)")


def update_hardware_state(**fields):
    allowed = {
        "arduino_connected", "pump_connected", "mode", "pump_status",
        "auto_enabled",
        "auto_status",
        "moisture_raw", "last_seen",
        "buzzer_status",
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
    allowed_exact = {"MODE:COLLECTION", "MODE:CARE", "STOP", "AUTO:OFF", "BUZZER:MAJOR", "BUZZER:SILENCE"}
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

