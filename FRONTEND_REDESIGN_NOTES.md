# SAPLOGUARD frontend redesign notes

## Page structure

The frontend now uses separate static HTML documents and ordinary browser links:

- `frontend/index.html` — Overview
- `frontend/monitoring.html` — Monitoring
- `frontend/fire-detection.html` — Fire Detection
- `frontend/watering.html` — Watering
- `frontend/helper.html` — Helper
- `frontend/saplocare.html` — Saplocare
- `frontend/plant-profiles.html` — Plant Profiles
- `frontend/digital-passport.html` — Digital Passport
- `frontend/settings.html` — Settings

The `body[data-page]` value tells the shared JavaScript which page is open. The shared `frontend/js/app.js` checks whether page-specific elements exist before binding controls or rendering page-specific content. Navigation uses normal `href` links; it does not replace sections or update browser history in JavaScript.

## Visual changes

- Replaced the left sidebar with a centered SAPLOGUARD brand heading, raster leaf mark, horizontal navigation and simple dropdowns.
- Added a wide botanical photograph to the Overview hero.
- Reworked the Overview into a four-column sensor reading panel, environmental suitability and recent activity.
- Reorganised Monitoring around one time selector, detailed moisture/light values, separate sensor charts, current weather and a compact expandable CSV viewer.
- Applied a creamy background, muted greens, thin separators and restrained panel borders while retaining the original CSS and existing components where practical.
- Added narrow-screen navigation and responsive two-column sensor readings.

## JavaScript and API changes

- Removed the old in-page navigation handler and clock code. Links now load the relevant HTML document.
- Renamed common selector/formatting helpers to descriptive names and added page checks around rendering and event handlers.
- Replaced the previous combined sensor chart with separate soil-moisture and light charts. The Monitoring time selector filters both charts and their detail calculations.
- The Monitoring page requests up to 10,000 sensor samples. The `/api/readings` endpoint cap was raised from 2,000 to 10,000; the supplied database contains 7,457 sensor samples.
- Overview recent activity combines saved care events, recent hardware command records and rule-based sensor anomaly alerts. AI recommendations are not placed in that timeline.
- Saplocare history now has expandable rows and a six-hour reminder based on the timestamp of the most recent successful `phytocare_scan` record.
- Weather requests show loading/error feedback. Weather timestamps and SQLite UTC timestamps are formatted with timezone handling.

The existing `frontend/js/api.js` and `frontend/js/config.js` connection mechanisms remain in place.

## Preserved functionality

The redesign retains the existing backend/API integration for status, readings, profiles, environmental overview, weather, plant assistant, plant identification, profile detection, Saplocare scan/compare/rescue/history, care events, watering hardware commands, anomaly checks, incident replay and Digital Passport. The existing SQLite database, sensor CSV, Arduino sketch, serial handler, AI modules, and hardware command queue were not replaced.

Manual pump control, Plant Care/Data Collection mode commands, automatic watering controls and moisture threshold validation remain on Watering. Existing plant profile creation/editing, AI detection suggestions, Helper chat, Saplocare photo scan/compare, and Digital Passport data remain available.

## Known backend limitations kept visible

These are limits of the supplied codebase, not simulated controls:

1. **Fire controls:** the current API does not expose remote fire-detection enable/disable, alarm silence, manual reset, or a fire-triggered pump sequence. Fire Detection reports the live digital sensor input and current automatic-watering state, but does not display non-working toggles. The small demonstration pump is not a fire-suppression device.
2. **Light measurements:** the LDR reports raw ADC readings. There is no configured lux conversion, so the interface labels it ADC rather than inventing lux values.
3. **Weather history:** the current weather endpoint returns a current external snapshot only. There is no historical weather series for a meaningful temperature/humidity trend graph.
4. **Watering suggestions:** no scheduled six-hour AI watering recommendation endpoint exists. The AI Helper can answer questions using the current plant/sensor context, but it does not run an independent recommendation schedule.
5. **Helper conversation:** the backend accepts an individual text question with current plant/sensor context. It does not persist a multi-turn chat history, accept attachments in chat, or send earlier messages as context. The existing image-identification tool remains separate.
6. **Saplocare images:** scan results and timestamps are stored, but the original photo file is not retained by the backend. The reminder is based on the last saved photo analysis; there is no automatic camera capture.
7. **Plant profiles:** the existing image-to-profile detection fills species, notes, temperature and humidity suggestions. It does not infer moisture/light ADC calibration. There is no profile-image storage or delete-profile endpoint.
8. **Settings:** connection details can still be entered in the frontend. Serial-port selection, weather coordinates, API provider credentials, calibration and other local backend settings remain configured on the computer running the backend rather than through new remote controls.

## Test results

- `node --check frontend/js/app.js` — passed.
- `python -m py_compile backend/api.py` — passed.
- API smoke test — `/api/status` returned HTTP 200; `/api/readings?limit=10000` returned HTTP 200 with 7,457 samples; `/api/overview` returned HTTP 200 with care events, hardware commands and anomaly fields.
- Static HTTP smoke test — all nine HTML routes, CSS, JavaScript and the two new image assets returned HTTP 200.
- `pytest -q` — 85 passed, 2 failed. The exact same two failures were reproduced against the original unmodified ZIP, both in `tests/test_watering.py`: `test_mode_changes_only_after_arduino_acknowledgement` and `test_unknown_acknowledgement_does_not_change_mode`. They are pre-existing watering-controller test failures and were not introduced by this frontend work.
- A headless Chromium visual run did not return DOM output before the command timeout in this runtime. A full visual/browser interaction check is still needed on the target laptop.
- Arduino serial communication, relay/pump behaviour, real sensor inputs, real AI credentials and external Vercel deployment still require manual testing with the actual hardware and deployment configuration.

## Running locally

From the project root, use separate terminals for the local serial logger and API bridge:

```bash
python main.py
uvicorn backend.api:app --host 127.0.0.1 --port 8000
```

Serve the `frontend/` directory with a static web server or deploy it as the Vercel static root. Set the frontend API base URL/token through Settings to match the local bridge and configured environment. The serial logger remains the only process that owns the Arduino serial port.


## Dark dashboard revision

The later visual revision changes the palette and presentation only: the page uses dark charcoal backgrounds and panels, restrained green accents, compact data tiles, a single-line desktop navigation bar and table-like detail sections. The large Overview photo hero is no longer shown. No sensor values, data sources, endpoint names, backend logic or hardware behaviour were changed as part of this visual revision.
