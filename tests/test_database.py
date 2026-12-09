import sqlite3

from backend import database


def test_database_initializes_and_saves_reading(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    monkeypatch.setattr(database, "DB_PATH", db_path)

    database.initialize_database()
    database.save_reading(620, 410, 1)

    rows = database.get_latest_readings()
    assert len(rows) == 1
    assert rows[0][2:] == (620, 410, 1)


def test_initialize_database_does_not_delete_existing_rows(tmp_path, monkeypatch):
    db_path = tmp_path / "preserve.db"
    monkeypatch.setattr(database, "DB_PATH", db_path)

    database.initialize_database()
    database.save_reading(600, 300, 1)
    database.initialize_database()

    rows = database.get_latest_readings()
    assert len(rows) == 1
    assert rows[0][2:] == (600, 300, 1)


def test_latest_readings_respects_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "limit.db")
    database.initialize_database()

    for value in range(5):
        database.save_reading(value, value + 10, 1)

    assert len(database.get_latest_readings(limit=2)) == 2


def test_save_reading_accepts_optional_values(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "optional.db")
    database.initialize_database()

    database.save_reading(moisture=500, light=None, ir=None)

    row = database.get_latest_readings()[0]
    assert row[2] == 500
    assert row[3] is None
    assert row[4] is None


def test_save_reading_preserves_explicit_ist_timestamp(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "ist.db")
    database.initialize_database()
    timestamp = "2026-11-05T21:15:00+05:30"
    database.save_reading(moisture=500, light=0, ir=None, timestamp=timestamp)
    row = database.get_latest_readings()[0]
    assert row[1] == timestamp


def test_fresh_database_starts_with_zero_sensor_readings(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "fresh.db")

    database.initialize_database()

    assert database.get_latest_readings() == []
    assert database.get_all_readings() == []



def test_hardware_command_queue_and_state(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "hardware.db")
    database.initialize_database()
    database.initialize_hardware_tables()

    command_id = database.enqueue_hardware_command("PUMP:1000")
    pending = database.claim_hardware_commands()
    assert pending == [{"id": command_id, "command": "PUMP:1000"}]

    database.finish_hardware_command(command_id, "SENT", "sent")
    database.update_hardware_state(
        arduino_connected=True, pump_connected=True,
        mode="PLANT_CARE", pump_status="READY", auto_enabled=False,
    )
    state = database.get_hardware_state()
    assert state["arduino_connected"] is True
    assert state["pump_connected"] is True
    assert state["mode"] == "PLANT_CARE"
    assert database.get_recent_hardware_commands()[0]["status"] == "SENT"


def test_hardware_command_queue_rejects_unsafe_or_unknown_commands(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "hardware-invalid.db")
    database.initialize_hardware_tables()
    import pytest
    for command in ("PUMP:5000", "PUMP:0", "AUTO:ON:1000", "RUN:PUMP"):
        with pytest.raises(ValueError):
            database.enqueue_hardware_command(command)
