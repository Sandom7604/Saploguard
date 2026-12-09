import json
import serial
from . import config as cf


def connect_arduino():
    try:
        port = serial.Serial(
            cf.SERIAL_PORT,
            cf.BAUD_RATE,
            timeout=cf.SERIAL_TIMEOUT
        )
        
        import time
        time.sleep(2)
        
        
        return port
    except (serial.SerialException, OSError) as error:
        print(f"Arduino connection error: {error}")
        return None


def read_sensor_data(port):
    if port is None or not port.is_open:
        return None

    raw_line = port.readline()
    if not raw_line:
        return None

    try:
        message = json.loads(raw_line.decode("utf-8").strip())
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None

    return message if isinstance(message, dict) else None


def send_command(port, command):
    if port is None or not port.is_open:
        return False

    try:
        port.write((command.strip() + "\n").encode("utf-8"))
        port.flush()
        return True
    except (serial.SerialException, OSError):
        return False
