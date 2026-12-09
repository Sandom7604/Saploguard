# SAPLOGUARD — HTML frontend + local hardware backend

This update adds a static HTML/CSS/JavaScript dashboard that can be deployed to Vercel while the Arduino and Python hardware bridge remain on the laptop. The original Streamlit dashboard is retained as a local fallback.

## Architecture

- `frontend/`: static website (no Node build step). Deploy this directory as the Vercel project root.
- `backend/api.py`: FastAPI service that reads the existing SQLite database and sends commands to the existing hardware command queue.
- `main.py`: remains the only process that owns the Arduino serial port. Do not start a second serial reader from the API.
- Gemini API key stays in the laptop's `.env`; it is never sent to the browser.

## 1. Install local dependencies

From the project root, activate the same Python virtual environment used by SAPLOGUARD and run:

```bash
pip install -r requirements.txt
```

## 2. Configure `.env`

Copy `.env.example` to `.env` if you do not already have one. Preserve your existing Gemini key, model settings, serial port, and weather coordinates. Add a unique random API token, for example generate one with:

```bash
python -c "import secrets; print(secrets.token_urlsafe(40))"
```

Put the generated value in `PHYTOGUARD_API_TOKEN`. Add the exact deployed Vercel origin to `PHYTOGUARD_ALLOWED_ORIGINS`, for example `https://your-project.vercel.app`. Do not commit `.env` or share the token publicly.

## 3. Start both local processes

Terminal 1 — Arduino logger / serial owner:

```bash
python main.py
```

Terminal 2 — local API:

```bash
uvicorn backend.api:app --host 127.0.0.1 --port 8000
```

The public health check is `http://127.0.0.1:8000/api/health`. Read-only telemetry routes are public for exhibition viewing; AI, profile edits, care-event writes and hardware commands require the bearer token.

## 4. Make the local API reachable over HTTPS

For Vercel to reach a backend running on the laptop, the API needs an HTTPS tunnel. Use a named Cloudflare Tunnel or equivalent HTTPS tunnel and forward only that hostname to `http://127.0.0.1:8000`. The read-only endpoints are intentionally public so exhibition visitors can see telemetry; AI requests, profile edits, care-event writes and hardware commands are protected by the operator token. If you put Cloudflare Access in front of the whole hostname, visitors will also need to sign in, so do that only if a private demo is intended. Do not port-forward 8000 on your router or expose the laptop directly to the public internet.

Set `window.SAPLOGUARD_CONFIG.API_BASE_URL` in `frontend/js/config.js` to the stable HTTPS tunnel URL before deployment (or enter it in Settings). Read-only telemetry is public. Enter `PHYTOGUARD_API_TOKEN` in Settings on the operator device to unlock Gemini actions, profile edits, care-event writes and hardware controls. The token is stored in session storage and is never embedded in the Vercel build.

## 5. Deploy to Vercel

1. Push the project repository to a private Git repository (do not include `.env`, SQLite database, CSV logs, or API secrets).
2. In Vercel, import the repository.
3. Set **Root Directory** to `frontend`.
4. Edit `js/config.js` and set `API_BASE_URL` to your stable HTTPS tunnel URL. This URL is public, but the API token is not.
5. Framework preset: **Other**.
6. Build command: leave empty / override disabled.
7. Output directory: `.`.
8. Deploy. The frontend is static; no server-side environment variables are needed in Vercel.
9. Add the final Vercel origin to `PHYTOGUARD_ALLOWED_ORIGINS` on the laptop and restart the API.

The API also allows Vercel preview subdomains via a restricted `*.vercel.app` origin pattern. For a custom domain, add that exact origin to `PHYTOGUARD_ALLOWED_ORIGINS`.

## Available frontend features

- Overview, live telemetry, charts, reading export, outdoor Open-Meteo weather
- Plant profiles, AI profile suggestions, editable care targets and sensor calibration
- PHYTOCARE visual scan, recovery photo comparison, rescue plan and case history
- Gemini plant-care assistant and species identification
- Rule-based anomaly watch
- Care timeline and downloadable JSON plant passport
- Watering and mode controls through the existing SQLite hardware command queue

## Important operating notes

- The laptop must remain powered on, connected to the internet, and running both `main.py` and the API while remote visitors use the site.
- The Arduino stays connected by USB to the laptop. Vercel never talks to the serial port.
- The operator token is a bearer credential. Treat it like a password. Do not put it in source code, Git, screenshots, or public exhibition materials. Read-only telemetry is intentionally public for exhibition viewing; all Gemini actions, profile changes, care-event writes and hardware commands require the operator token. The tunnel should expose only this API service, not general access to your laptop.
- Pump actions are guarded by the backend's Arduino connection, configured pump state and Plant Care Mode. The Arduino firmware remains the final safety layer. The `PUMP_CONNECTED` firmware flag is a configuration declaration, not proof of physical continuity. Only use supervised low-voltage pump hardware; keep water away from electronics.
- Temperature and humidity come from Open-Meteo outdoor weather context, not sensors mounted at the plant.
- If the local backend is unavailable, the website still loads but live data, AI and hardware controls are unavailable.
- The existing Streamlit app remains in `dashboard/app.py` and can still be run locally as a fallback.

## API smoke test

With the API running, test the public health route:

```bash
curl http://127.0.0.1:8000/api/health
```

Read-only status check (no token required):

```bash
curl http://127.0.0.1:8000/api/status
```


## Exhibition feature parity additions

The static frontend includes an incident replay view combining recorded sensor history, saved care events and rule-based anomaly flags. The replay scrubber moves through actual stored readings; it does not invent missing events.

Configure Gemini in the local `.env` (never in the Vercel frontend):

```env
GEMINI_MODEL=gemini-3.5-flash-lite
GEMINI_FALLBACK_MODEL=gemini-3.8-flash
```

Restart the local API after changing `.env`. Model availability depends on the models enabled for the API key.
