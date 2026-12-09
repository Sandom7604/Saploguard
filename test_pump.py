"""
Standalone, supervised pump test.

IMPORTANT:
- Close main.py, Streamlit and Arduino Serial Monitor first.
- The Arduino sketch must have PUMP_CONNECTED = true.
- Only connect the low-voltage pump circuit after relay wiring is checked.
- Keep water away from the Arduino, laptop and relay electronics.
"""

import time

from backend import config
from backend.serial_handler import connect_arduino, read_sensor_data, send_command

MAX_TEST_MS = 3000


def read_until_ack(port, expected_type, timeout_seconds=4):
    deadline = time.time() + timeout_seconds

    while time.time() < deadline:
        message = read_sensor_data(port)
        if message is None:
            continue

        if message.get("type") == expected_type:
            return message

    return None


def request_and_wait(port, command, expected_type):
    if not send_command(port, command):
        print("Could not send command.")
        return None

    response = read_until_ack(port, expected_type)
    if response is None:
        print("No Arduino acknowledgement received.")
    else:
        print("Arduino:", response)
    return response


def main():
    print("PHYTOGUARD PUMP TEST")
    print("This test opens the Arduino serial port exclusively.")
    print("Stop main.py / dashboard / Serial Monitor before continuing.")

    confirm = input("Type TEST to continue: ").strip()
    if confirm != "TEST":
        print("Cancelled.")
        return

    port = connect_arduino()
    if port is None:
        print("Could not connect to Arduino.")
        return

    try:
        # Start in safe mode and verify Arduino reports it.
        response = request_and_wait(port, "MODE:COLLECTION", "mode")
        if not response or response.get("mode") != "DATA_COLLECTION":
            print("Could not verify Data Collection Mode. Aborting.")
            return

        print("\n1. Switch to Plant Care Mode")
        print("2. Run a short pump test (maximum 3 seconds)")
        print("3. Stop pump")
        print("4. Return to Data Collection Mode")
        print("Q. Quit")

        while True:
            choice = input("\nChoose: ").strip().lower()

            if choice == "1":
                request_and_wait(port, "MODE:CARE", "mode")

            elif choice == "2":
                duration_text = input("Duration in milliseconds (1-3000): ").strip()
                if not duration_text.isdigit():
                    print("Enter a whole number.")
                    continue

                duration_ms = int(duration_text)
                if not 1 <= duration_ms <= MAX_TEST_MS:
                    print("Duration must be between 1 and 3000 ms.")
                    continue

                response = request_and_wait(
                    port, f"PUMP:{duration_ms}", "pump"
                )
                if response and response.get("status") == "ON":
                    print("Pump command accepted. Waiting for automatic stop...")
                    time.sleep((duration_ms / 1000) + 0.5)
                    print("Check the physical setup and moisture readings.")

            elif choice == "3":
                request_and_wait(port, "STOP", "pump")

            elif choice == "4":
                request_and_wait(port, "MODE:COLLECTION", "mode")

            elif choice == "q":
                send_command(port, "STOP")
                send_command(port, "MODE:COLLECTION")
                print("Stop and Collection Mode commands sent.")
                break

            else:
                print("Unknown option.")

    finally:
        try:
            send_command(port, "STOP")
            send_command(port, "MODE:COLLECTION")
            port.close()
        except Exception:
            pass
        print("Serial port closed.")


if __name__ == "__main__":
    main()
