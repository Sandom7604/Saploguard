# SAPLOGUARD

**AI-powered smart plant monitoring and care system**

SAPLOGUARD combines Arduino sensor monitoring, local data storage, plant profiles, weather context, optional Gemini-powered plant image analysis and assistance.

## Current software capabilities

- Arduino Nano sensor logging for soil moisture, light and IR.
- SQLite storage and CSV backup.
- Streamlit dashboard connected to the local SQLite database.
- Plant profile creation and environmental target ranges.
- Outdoor temperature and humidity lookup through Open-Meteo.
- Optional Gemini plant identification, visual symptom analysis and plant assistant.
- Rule-based sensor anomaly checks.
- Plant care timeline and saved AI assessment history.
- Dedicated PHYTOCARE workspace with symptom scans, photo recovery comparisons, rescue plans and case history.
- Explainable environmental suitability score and next-best-action guidance.
- Plant Passport export with optional scannable QR code.
- Recent sensor incident replay and optional AI change summaries.
- Arduino-confirmed pump connection state, dashboard Watering Control page, manual one-second watering pulse, emergency stop, and opt-in threshold-based automatic watering.
- A SQLite command bridge so `main.py` remains the sole Arduino serial-port owner while the Streamlit dashboard queues pump/mode commands.

Some features require setup and validation. See `README_INTEGRATION.md` for details and limitations.

## Project structure

```text
SAPLOGUARD/
├── ai/                 # Gemini image analysis and assistant
├── arduino/            # Arduino firmware
├── backend/            # Database, sensor, profiles, weather, anomalies, watering
├── dashboard/          # Streamlit dashboard
├── data/               # SQLite database and CSV logs
├── tests/              # Pytest suite
├── main.py             # Single Arduino serial logger
├── requirements.txt
├── .env.example
└── README_INTEGRATION.md
```

## Setup on Fedora/Linux

```bash
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

Optional Gemini integration:

```bash
pip install google-genai
cp .env.example .env
```

Add your own `GEMINI_API_KEY` to `.env`. Never share or commit `.env`.

Optional QR passport support is included in the main requirements. Set `PHYTOGUARD_PUBLIC_URL` in `.env` to a URL that exhibition visitors can reach (for example, the laptop's LAN address when both devices share Wi-Fi). Do not use `localhost` for visitor QR codes.

## Fresh setup (empty database)

This package intentionally contains **no SQLite database, no CSV readings and no demo sensor dataset**. On first launch, SAPLOGUARD creates the database schema with zero sensor rows. The dashboard shows an awaiting-data state until the Arduino logger receives genuine readings. Do not copy in example readings for an exhibition demonstration.

For moisture-only data collection, `arduino/moisture_collection.ino` reads A0 every two seconds and emits `light: null`; it has no pump controls. For the integrated LDR + dashboard watering features, connect the LDR to A1 and upload the full `arduino/phytoguard.ino` firmware. It sends real light ADC values and reports its pump configuration at startup. Do not use a zero as a placeholder for an unconnected LDR.

### IR / fire-signal demonstration

The integrated firmware also reads the digital output of an IR/flame-sensor module on Arduino D2. Connect the module digital output (DO) to D2, VCC to the module-rated supply, and GND to Arduino GND. The current firmware assumes an active-LOW module: LOW is displayed as an IR signal alert and HIGH as no signal. Adjust the module output polarity in code if your module behaves differently. `main.py` plays `Sound.mp3` when the signal changes into the alert state. The dashboard Fire Alert page shows the live state and recent signal count.

This is an educational sensor demonstration, not a certified fire alarm. IR sensors can produce false alerts or miss hazards. Never create a flame to test this project, and never rely on it for real fire safety.

## Run

Start the Arduino logger in one terminal:

```bash
python main.py
```

Start the dashboard in a second terminal from the project root:

```bash
streamlit run dashboard/app.py
```

The dashboard reads SQLite and does not open the serial port. Keep `main.py` as the only process reading the Arduino serial connection. Close the Arduino IDE Serial Monitor before starting the logger. On Fedora, prevent automatic suspend while collecting; screen lock is fine, but system suspend stops logging.

## Tests

```bash
pytest -q
```

The tests use temporary databases and simulated serial devices. They do not energise the pump or test physical hardware.

## Safety and validation

- Pump control is disabled until the Arduino reports `PUMP_CONNECTED = true`. This is the single hardware configuration boolean in `arduino/phytoguard.ino`; do not add a second Python-side setting.
- Keep `PUMP_CONNECTED = false` until the low-voltage relay/pump circuit has been checked with adult supervision. Never connect mains voltage or power the pump from the Nano 5V pin.
- Run `python main.py` and Streamlit together. The logger owns the serial port and relays dashboard commands from the SQLite queue. Do not open Arduino Serial Monitor at the same time.
- Manual dashboard watering is a one-second pulse. Arduino firmware enforces a three-second hard maximum and 60-second cooldown, independent of Python.
- Automatic watering is OFF by default. Enable it only in Plant Care Mode after calibrating a raw ADC dry-soil threshold for this exact probe and pot. The firmware uses one-second pulses, hysteresis and a 60-second cooldown.
- Removing the moisture probe is not a valid watering trigger. A near-air ADC guard catches the previously observed approximately 1000-count reading, but analogue hardware cannot guarantee detection of every disconnected-probe fault. Keep the probe inserted during automatic operation; use the supervised manual button for a pump demonstration.
- Raw moisture/light ADC values are not percentages or lux.
- Weather API values describe outdoor conditions, not the plant's microclimate.
- AI image results are possible observations, not confirmed diagnoses.
- The Arduino sketch and physical wiring still require separate upload and hardware testing.

### Timezone handling

New sensor readings are timestamped in **India Standard Time (Asia/Kolkata, UTC+05:30)**. The CSV uses an ISO-8601 timestamp column (`timestamp_iso8601`) so the timezone offset is explicit. The dashboard converts stored timestamps, including older UTC records, to IST for display. Existing database readings are preserved.

The dashboard now opens in a light theme and includes a Light/Dark appearance selector in the sidebar.


## Static web frontend (Vercel)

A standalone HTML/CSS/JavaScript frontend and authenticated FastAPI bridge are available in `frontend/` and `backend/api.py`. See [`README_WEB_DEPLOYMENT.md`](README_WEB_DEPLOYMENT.md) for the hybrid Vercel + local Arduino setup. The original Streamlit dashboard remains available as a local fallback.
# Phytoguard-FINAL
