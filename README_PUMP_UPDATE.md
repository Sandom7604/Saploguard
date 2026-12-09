# SAPLOGUARD pump and logger update

This update is based on the source files in the supplied `phytoguard_compr.zip`.
It does not replace the dashboard or plant-assistance features.

## Files changed

- `arduino/phytoguard.ino`
- `backend/config.py`
- `backend/serial_handler.py`
- `backend/sensor_processor.py`
- `backend/watering.py`
- `main.py`
- `test_pump.py`
- `test_serial.py`

The existing `backend/database.py` and `data/phytoguard.db` are intentionally unchanged.

## Pump disconnected / collection setup

1. Leave `PUMP_CONNECTED = false` in `arduino/phytoguard.ino`.
2. Keep the relay and pump disconnected.
3. Upload the firmware.
4. Run `python main.py`.
5. The logger explicitly sends `MODE:COLLECTION`; Arduino starts in Collection Mode.
6. Sensor messages are saved to the existing SQLite database and appended to `data/sensor_readings.csv`.

The logger ignores pump/mode acknowledgement messages and saves only messages with `"type":"sensor"`.

## When the relay and pump are later connected

Do not simply change the setting and connect wires while powered.

1. Disconnect USB and the separate pump supply before changing wiring.
2. Check the low-voltage relay contact wiring and pump supply polarity/voltage.
3. Set `PUMP_CONNECTED = true`.
4. Upload the firmware again.
5. First verify relay OFF at startup with the pump power disconnected.
6. Test relay switching with the pump load disconnected.
7. Only after the wiring is verified, conduct a supervised short pump test.

Do not connect the pump to the Arduino 5V pin. Keep water away from electronics.
This project code is intended for a low-voltage pump and relay, not mains wiring.

## Pump test

Close `main.py`, any dashboard process using serial, and Arduino Serial Monitor.
Only one program can own the Arduino serial port at a time.

Run:

```bash
python test_pump.py
```

The script asks for an explicit confirmation, starts in Collection Mode, and provides Plant Care Mode, short manual watering, STOP, and return-to-Collection options.

Arduino enforces:
- Pump configured as connected
- Plant Care Mode required
- Maximum 3000 ms runtime
- 10-second cooldown
- Hardware-side automatic stop at maximum runtime

In the original standalone controller update, automatic watering remained disabled. The later integrated dashboard controls and opt-in threshold mode are documented below.

## Sensor values

Moisture and light are saved as raw 0-1023 ADC readings. They are not percentages or lux.
Unconnected analog inputs can float and produce plausible-looking values. Verify each sensor's wiring before treating readings as real data.

## Serial ownership

`main.py`, `test_pump.py`, `test_serial.py`, Arduino Serial Monitor, and a future Streamlit controller must not open the same serial port simultaneously.

For the eventual dashboard, use one serial-owning process and route sensor messages and pump acknowledgements through it.


## Automated tests

The test suite is in `tests/`.

Run it from the project root:

```bash
python -m pip install -r requirements.txt
python -m pytest -v
```

The tests cover:

- Sensor message validation and ADC bounds
- SQLite initialization, inserts, limits, optional values, and preservation of existing rows
- Serial JSON parsing, invalid input, closed ports, command writes, and serial failures
- Watering controller mode handling, pump-disconnected behaviour, duration limits, STOP, and acknowledgements
- Sensor processing
- CSV creation, appending, and preservation of an existing CSV
- Main logger startup, collection-mode request, sensor saving, and clean shutdown

The tests use fake serial ports. They do not connect to the Arduino or energize the pump.

## Latest test run

- Result: **61 passed**
- Python compilation check: **passed**

The Arduino sketch has not been compiled with an Arduino toolchain or tested on physical hardware in this environment. Before using the pump, verify the relay module, active-LOW behaviour, power supply, and pump wiring with the pump load disconnected first.


## Dashboard watering controls (integrated build)

The latest build now includes a **Watering Control** dashboard page. Keep `python main.py` running; it is the only process that owns the Arduino serial port. The dashboard writes commands to a short-lived SQLite queue and displays the latest Arduino-reported state. Commands that wait more than 15 seconds expire rather than activating later.

- `PUMP_CONNECTED` is the single hardware connection boolean in `arduino/phytoguard.ino`. Python reads the Arduino's startup JSON report; there is no separate Python configuration switch.
- Switch to Plant Care Mode before using manual watering.
- `WATER NOW` requests a one-second pulse; `STOP PUMP` sends a stop command and disables auto mode.
- Auto mode requires a manually calibrated raw ADC dry-soil threshold and an explicit dashboard confirmation. It is off at boot and in Data Collection Mode.
- Arduino enforces a 3-second hard runtime limit, 60-second cooldown, one-second automatic pulses and hysteresis.
- A near-air ADC guard can reject the known probe-out reading around 1000, but it is not guaranteed sensor-disconnection detection. Keep the probe inserted during auto mode.

Do not enable the pump output until the low-voltage relay and pump wiring have been verified under adult supervision. Never use mains voltage. The code changes have automated software tests only; the Arduino sketch and physical pump still require separate validation.
