from backend.serial_handler import connect_arduino, read_sensor_data
from backend.sensor_processor import ir_data, moisture_data, light_data

port = connect_arduino()

if port is None:
    print("Python failed to connect to Arduino.")
    raise SystemExit(1)

try:
    while True:
        data = read_sensor_data(port)

        if data is None or data.get("type") != "sensor":
            continue

        processed_ir = ir_data(data)
        processed_moisture = moisture_data(data)
        processed_light = light_data(data)

        if None in (processed_ir, processed_moisture, processed_light):
            print("Invalid sensor reading:", data)
            continue

        print({**processed_ir, **processed_moisture, **processed_light})

except KeyboardInterrupt:
    print("\nSensor test stopped.")

finally:
    port.close()
