
import csv
import time

from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
import serial

from backend import config
from backend.database import (
    initialize_database,
    initialize_hardware_tables,
    save_reading,
    DB_PATH,
    claim_hardware_commands,
    finish_hardware_command,
    update_hardware_state,
    save_watering_event,
)
from backend.serial_handler import (
    connect_arduino,
    read_sensor_data,
    send_command,
)


CSV_PATH = Path(__file__).resolve().parent / "data" / "sensor_readings.csv"


def initialize_csv():
    CSV_PATH.parent.mkdir(parents=True, exist_ok=True)

    if not CSV_PATH.exists() or CSV_PATH.stat().st_size == 0:
        with CSV_PATH.open("w", newline="", encoding="utf-8") as file:
            writer = csv.writer(file)
            writer.writerow([
                "timestamp_iso8601",
                "moisture_raw",
                "light_raw",
                "ir"
            ])
        return

    with CSV_PATH.open("r", newline="", encoding="utf-8") as file:
        rows = list(csv.reader(file))

    if rows and rows[0] and rows[0][0] in (
        "timestamp_utc",
        "timestamp_ist"
    ):
        rows[0][0] = "timestamp_iso8601"

        temp_path = CSV_PATH.with_suffix(CSV_PATH.suffix + ".tmp")

        with temp_path.open("w", newline="", encoding="utf-8") as file:
            csv.writer(file).writerows(rows)

        temp_path.replace(CSV_PATH)


def save_csv(timestamp, moisture, light, ir):
    with CSV_PATH.open("a", newline="", encoding="utf-8") as file:
        csv.writer(file).writerow([
            timestamp,
            moisture,
            light,
            ir
        ])

        file.flush()


def validate_sensor_message(message):
    if not isinstance(message, dict):
        return None

    if message.get("type") not in (None, "sensor"):
        return None

    moisture = message.get("moisture")
    light = message.get("light")
    ir = message.get("ir")

    if type(moisture) is not int or not 0 <= moisture <= 1023:
        return None

    if light is not None:
        if type(light) is not int or not 0 <= light <= 1023:
            return None

    if ir is not None:
        if type(ir) is not int or ir not in (0, 1):
            return None

    return moisture, light, ir


def process_hardware_message(message):
    """Save Arduino hardware status messages."""

    if not isinstance(message, dict):
        return

    kind = message.get("type")

    now = datetime.now(
        ZoneInfo("Asia/Kolkata")
    ).isoformat(timespec="seconds")

    if kind == "config" and type(message.get("pump_connected")) is bool:
        update_hardware_state(
            arduino_connected=True,
            pump_connected=message["pump_connected"],
            last_seen=now
        )

    elif kind == "mode":
        update_hardware_state(
            arduino_connected=True,
            mode=message.get("mode", "UNKNOWN"),
            last_seen=now
        )

    elif kind == "pump":
        pump_status = message.get("status", "UNKNOWN")
        update_hardware_state(
            arduino_connected=True,
            pump_status=pump_status,
            last_seen=now
        )
        if pump_status in {
            "ON", "AUTO_ON", "FIRE_AUTO_ON", "OFF", "STOP_COMMAND_RECEIVED",
            "PULSE_COMPLETE", "MAX_RUNTIME_REACHED", "FIRE_CLEARED", "NOT_CONNECTED",
            "DISABLED_IN_COLLECTION_MODE", "BUSY", "COOLDOWN", "INVALID_DURATION",
        }:
            save_watering_event(
                pump_status,
                message.get("duration_ms", 0),
                safeguard_result=pump_status if pump_status not in {"ON", "AUTO_ON", "FIRE_AUTO_ON", "OFF", "PULSE_COMPLETE"} else "",
            )

    elif kind == "auto":
        auto_status = message.get("status", "UNKNOWN")
        update_hardware_state(
            arduino_connected=True,
            auto_enabled=message.get("enabled") is True,
            auto_status=auto_status,
            last_seen=now
        )
        if auto_status == "PUMP_MAY_NOT_BE_WORKING":
            db.log_care_event(db.get_active_plant_id(), "Pump may not be working", "Moisture did not respond after three hourly watering retries. Check the pump, tubing, reservoir, and probe.")

    elif kind == "buzzer":
        update_hardware_state(
            arduino_connected=True,
            buzzer_status=message.get("status", "UNKNOWN"),
            last_seen=now
        )


def dispatch_hardware_commands(port):
    """Send dashboard commands to Arduino."""

    for item in claim_hardware_commands():
        command_id = item["id"]
        command = item["command"]

        if send_command(port, command):
            finish_hardware_command(
                command_id,
                "SENT",
                "Sent to Arduino; awaiting hardware acknowledgement"
            )
        else:
            finish_hardware_command(
                command_id,
                "FAILED",
                "Could not write command to Arduino"
            )


def main():
    initialize_database()
    initialize_hardware_tables()
    initialize_csv()

    print("SAPLOGUARD SENSOR + HARDWARE BRIDGE")
    print("Mode: DATA COLLECTION on startup")
    print("Pump connection is reported by Arduino firmware.")
    print(f"Database: {DB_PATH}")
    print(f"CSV backup: {CSV_PATH}")
    print("Fire detection: ENABLED")
    print("Keep this process running while using dashboard controls.")
    print("Press CTRL+C to stop.\n")

    port = None
    total = 0

    # Tracks whether the fire alert is already active.
    fire_detected = False

    try:
        while True:

            if port is None or not port.is_open:

                print(f"Connecting to Arduino at {config.SERIAL_PORT}...")

                port = connect_arduino()

                if port is None:
                    update_hardware_state(
                        arduino_connected=False,
                        pump_connected=None,
                        auto_enabled=False
                    )

                    print(
                        f"Retrying in {config.RECONNECT_DELAY} seconds..."
                    )

                    time.sleep(config.RECONNECT_DELAY)
                    continue

                update_hardware_state(
                    arduino_connected=True,
                    pump_connected=None,
                    mode="UNKNOWN",
                    pump_status="UNKNOWN"
                )

                if not send_command(port, "MODE:COLLECTION"):
                    port.close()
                    port = None

                    update_hardware_state(
                        arduino_connected=False,
                        pump_connected=None
                    )

                    time.sleep(config.RECONNECT_DELAY)
                    continue

                print(
                    "Connected. Collection mode requested; "
                    "waiting for Arduino configuration."
                )

            try:
                dispatch_hardware_commands(port)

                message = read_sensor_data(port)

                if message is None:
                    continue

                process_hardware_message(message)

                reading = validate_sensor_message(message)

                if reading is None:
                    continue

                moisture, light, ir = reading

                timestamp = datetime.now(
                    ZoneInfo("Asia/Kolkata")
                ).isoformat(timespec="seconds")

                save_reading(
                    timestamp=timestamp,
                    moisture=moisture,
                    light=light,
                    ir=ir
                )

                save_csv(
                    timestamp,
                    moisture,
                    light,
                    ir
                )

                update_hardware_state(
                    arduino_connected=True,
                    moisture_raw=moisture,
                    last_seen=timestamp
                )

                total += 1

                print(
                    f"{timestamp} | "
                    f"moisture ADC={moisture} | "
                    f"light ADC={light} | "
                    f"Fire sensor={ir} | "
                    f"records={total}"
                )

                if ir == 0 and not fire_detected:

                    fire_detected = True

                    print("\nFIRE! FIRE! FIRE!")


                elif ir == 1 and fire_detected:

                    fire_detected = False

                    print("\nFire alert cleared. System monitoring resumed.")

            except (serial.SerialException, OSError) as error:

                print(f"\nArduino connection lost: {error}")

                try:
                    port.close()
                except Exception:
                    pass

                port = None

                update_hardware_state(
                    arduino_connected=False,
                    pump_connected=None,
                    auto_enabled=False
                )

                time.sleep(config.RECONNECT_DELAY)

    except KeyboardInterrupt:

        print("\nStopping SAPLOGUARD logger and hardware bridge...")

    finally:

        if port is not None:

            try:
                send_command(port, "STOP")
                send_command(port, "MODE:COLLECTION")
                port.close()
            except Exception:
                pass

        update_hardware_state(
            arduino_connected=False,
            pump_connected=None,
            auto_enabled=False
        )

        print(
            f"Stopped. Sensor records added this session: {total}"
        )

        print("Existing database and CSV records were preserved.")


if __name__ == "__main__":
    main()
