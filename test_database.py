from backend.database import (
    initialize_database,
    save_reading,
    get_latest_readings
)

initialize_database()

# Test with sample values
save_reading(moisture=450, light=700, ir=1)

readings = get_latest_readings()

for reading in readings:
    print(reading)