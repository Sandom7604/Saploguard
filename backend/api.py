"""Local PHYTOGUARD API bridge for the Vercel-hosted static frontend.

Run alongside main.py: uvicorn backend.api:app --host 127.0.0.1 --port 8000
The Arduino serial port remains owned exclusively by main.py.
"""
from __future__ import annotations

import hmac
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

from backend import database as db  
from backend.plant_manager import environmental_score_breakdown  
from backend.weather import get_weather  
from backend.anomaly import detect_anomalies  
from ai.assistant import summarize_plant_changes  
from ai.assistant import (  
    analyze_plant_image, ask_plant_assistant, compare_plant_photos,
    create_rescue_plan, detect_plant_profile_parameters,
)

@asynccontextmanager
async def lifespan(_app):
    db.initialize_database()
    db.initialize_hardware_tables()
    yield


app = FastAPI(title="SAPLOGUARD Local API", version="1.0.0", docs_url=None, redoc_url=None, lifespan=lifespan)

allowed_origins = [
    origin.strip().rstrip("/")
    for origin in os.getenv(
        "PHYTOGUARD_ALLOWED_ORIGINS",
        "http://127.0.0.1:5500"
    ).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],)

bearer = HTTPBearer(auto_error=False)


def require_token(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
    expected = os.getenv("PHYTOGUARD_API_TOKEN", "").strip()
    if not expected:
        raise HTTPException(503, "Local API is not configured. Set PHYTOGUARD_API_TOKEN in .env and restart the API.")
    supplied = credentials.credentials if credentials else ""
    if not supplied or not hmac.compare_digest(supplied, expected):
        raise HTTPException(401, "Invalid or missing PHYTOGUARD access token.")
    return True


class ProfileInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    species: str = ""
    location: str = ""
    notes: str = ""
    moisture_min: float | None = None
    moisture_max: float | None = None
    light_min: float | None = None
    light_max: float | None = None
    temperature_min: float | None = None
    temperature_max: float | None = None
    humidity_min: float | None = None
    humidity_max: float | None = None

    def validate_ranges(self):
        pairs = [(self.moisture_min, self.moisture_max), (self.light_min, self.light_max),
                 (self.temperature_min, self.temperature_max), (self.humidity_min, self.humidity_max)]
        for low, high in pairs:
            if low is not None and high is not None and high < low:
                raise HTTPException(422, "A target range maximum cannot be lower than its minimum.")


class QuestionInput(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    plant_id: int | None = None
    weather: dict[str, Any] | None = None


class PlantIdInput(BaseModel):
    plant_id: int


class CareEventInput(BaseModel):
    plant_id: int
    event_type: str = Field(min_length=1, max_length=80)
    notes: str = Field(default="", max_length=1000)


class CommandInput(BaseModel):
    action: str
    threshold: int | None = None
    calibrated: bool = False


def _profile(plant_id: int | None):
    if plant_id is None:
        return None
    profile = db.get_plant_profile(plant_id)
    if not profile:
        raise HTTPException(404, "Plant profile not found.")
    return profile


def _readings():
    rows = db.get_latest_readings(1)
    if not rows:
        return {"moisture": None, "light": None, "ir": None, "timestamp": None}
    row = rows[0]
    return {"id": row[0], "timestamp": row[1], "moisture": row[2], "light": row[3], "ir": row[4]}


def _safe_profile_context(profile):
    if not profile:
        return None
    keys = ("name", "species", "moisture_min", "moisture_max", "light_min", "light_max",
            "temperature_min", "temperature_max", "humidity_min", "humidity_max")
    return {key: profile.get(key) for key in keys}



@app.get("/api/health")
def health():
    
    return {"ok": True, "service": "PHYTOGUARD Local API", "version": app.version}


@app.get("/api/status")
def status():
    hardware = db.get_hardware_state()
    readings = _readings()
    profiles = db.get_plant_profiles()
    return {"hardware": hardware, "latest": readings, "profile_count": len(profiles),
            "database": "connected", "logger_hint": "Start python main.py to stream Arduino readings."}


@app.get("/api/readings")
def readings(limit: int = 300):
    limit = max(1, min(limit, 10000))
    rows = db.get_latest_readings(limit)
    items = [{"id": r[0], "timestamp": r[1], "moisture": r[2], "light": r[3], "ir": r[4]} for r in reversed(rows)]
    return {"items": items, "count": len(items)}


@app.get("/api/profiles")
def profiles():
    return {"items": db.get_plant_profiles()}


@app.post("/api/profiles")
def create_profile(payload: ProfileInput, _: bool = Depends(require_token)):
    payload.validate_ranges()
    data = payload.model_dump()
    data["name"] = data["name"].strip()
    if not data["name"]:
        raise HTTPException(422, "Plant name is required.")
    db.save_plant_profile(data)
    with db.get_connection() as connection:
        row = connection.execute("SELECT * FROM plant_profiles WHERE name=? ORDER BY id DESC LIMIT 1", (data["name"],)).fetchone()
    return {"item": dict(row) if row else None}


@app.put("/api/profiles/{plant_id}")
def update_profile(plant_id: int, payload: ProfileInput, _: bool = Depends(require_token)):
    payload.validate_ranges()
    if not db.get_plant_profile(plant_id):
        raise HTTPException(404, "Plant profile not found.")
    db.update_plant_profile(plant_id, payload.model_dump())
    return {"item": db.get_plant_profile(plant_id)}


@app.get("/api/overview")
def overview(plant_id: int | None = None, temperature: float | None = None, humidity: float | None = None):
    profile = _profile(plant_id)
    current = _readings()
    score_readings = {"moisture": current.get("moisture"), "light": current.get("light"),
                      "temperature": temperature, "humidity": humidity}
    score = environmental_score_breakdown(score_readings, profile) if profile else None
    reading_columns = ("id", "timestamp", "moisture", "light", "ir")
    recent_readings = [
        dict(zip(reading_columns, row))
        for row in db.get_latest_readings(limit=1000)
    ]
    return {
        "latest": current,
        "hardware": db.get_hardware_state(),
        "profile": profile,
        "score": score,
        "care_events": db.get_care_events(plant_id, limit=10) if plant_id else [],
        "hardware_commands": db.get_recent_hardware_commands(8),
        "anomalies": detect_anomalies(recent_readings)[-8:],
        "assessments": db.get_ai_assessments(plant_id, limit=6) if plant_id else [],
    }


@app.get("/api/weather")
def weather():
    latitude = float(os.getenv("WEATHER_LATITUDE", "20.2961"))
    longitude = float(os.getenv("WEATHER_LONGITUDE", "85.8245"))
    try:
        return get_weather(latitude, longitude)
    except Exception as exc:
        raise HTTPException(502, f"Outdoor weather is unavailable: {exc}") from exc


@app.post("/api/assistant")
async def assistant(payload: QuestionInput, _: bool = Depends(require_token)):
    profile = _profile(payload.plant_id)
    current = _readings()
    history = db.get_care_events(payload.plant_id, limit=8) if payload.plant_id else []
    answer = await run_in_threadpool(ask_plant_assistant, payload.question.strip(),
        _safe_profile_context(profile), current, payload.weather or {}, history)
    if answer:
        db.save_ai_assessment(payload.plant_id, "assistant", answer)
    return {"answer": answer or "The AI returned no displayable text. Please try again."}


async def _read_image(upload: UploadFile):
    allowed = {"image/jpeg", "image/png", "image/webp"}
    if upload.content_type not in allowed:
        raise HTTPException(415, "Upload a JPG, PNG or WebP image.")
    data = await upload.read()
    if not data or len(data) > 8 * 1024 * 1024:
        raise HTTPException(413, "Image must be non-empty and no larger than 8 MB.")
    return data, upload.content_type


@app.post("/api/identify")
async def identify(image: UploadFile = File(...), _: bool = Depends(require_token)):
    data, mime = await _read_image(image)
    result = await run_in_threadpool(analyze_plant_image, data, mime, "identify")
    db.save_ai_assessment(None, "identification", result)
    return {"result": result}


@app.post("/api/profile-detect")
async def profile_detect(image: UploadFile = File(...), _: bool = Depends(require_token)):
    data, mime = await _read_image(image)
    result = await run_in_threadpool(detect_plant_profile_parameters, data, mime)
    return {"suggestions": result}


@app.post("/api/phytocare/scan")
async def phytocare_scan(plant_id: int, image: UploadFile = File(...), _: bool = Depends(require_token)):
    profile = _profile(plant_id)
    data, mime = await _read_image(image)
    result = await run_in_threadpool(analyze_plant_image, data, mime, "health", _safe_profile_context(profile), _readings())
    db.save_ai_assessment(plant_id, "phytocare_scan", result)
    db.log_care_event(plant_id, "Saplocare assessment", "A visual plant-health assessment was saved.")
    return {"result": result}


@app.post("/api/phytocare/compare")
async def phytocare_compare(plant_id: int, before: UploadFile = File(...), after: UploadFile = File(...), _: bool = Depends(require_token)):
    profile = _profile(plant_id)
    before_data, before_mime = await _read_image(before)
    after_data, after_mime = await _read_image(after)
    result = await run_in_threadpool(compare_plant_photos, before_data, before_mime, after_data, after_mime, _safe_profile_context(profile))
    db.save_ai_assessment(plant_id, "recovery_comparison", result)
    return {"result": result}


@app.post("/api/phytocare/rescue")
async def phytocare_rescue(payload: PlantIdInput, _: bool = Depends(require_token)):
    profile = _profile(payload.plant_id)
    cases = db.get_ai_assessments(payload.plant_id, limit=10)
    previous = next((x["result"] for x in cases if x["assessment_type"] in ("phytocare_scan", "recovery_comparison")), None)
    result = await run_in_threadpool(create_rescue_plan, _safe_profile_context(profile), _readings(), previous,
                                     db.get_care_events(payload.plant_id, limit=10))
    db.save_ai_assessment(payload.plant_id, "rescue_plan", result)
    db.log_care_event(payload.plant_id, "Rescue plan generated", "PHYTOCARE generated a care plan.")
    return {"result": result}


@app.get("/api/phytocare/history")
def phytocare_history(plant_id: int):
    _profile(plant_id)
    return {"items": db.get_ai_assessments(plant_id, limit=40)}


@app.get("/api/care-events")
def care_events(plant_id: int):
    _profile(plant_id)
    return {"items": db.get_care_events(plant_id, limit=100)}


@app.post("/api/care-events")
def add_care_event(payload: CareEventInput, _: bool = Depends(require_token)):
    _profile(payload.plant_id)
    db.log_care_event(payload.plant_id, payload.event_type, payload.notes)
    return {"ok": True, "items": db.get_care_events(payload.plant_id, limit=100)}


@app.get("/api/hardware")
def hardware():
    return {
        "state": db.get_hardware_state(),
        "commands": db.get_recent_hardware_commands(12),
    }


@app.post("/api/hardware/command")
def hardware_command(payload: CommandInput, _: bool = Depends(require_token)):
    state = db.get_hardware_state()
    if not state.get("arduino_connected"):
        raise HTTPException(409, "Arduino/logger is offline. Start python main.py first.")
    if payload.action == "collection":
        command = "MODE:COLLECTION"
    elif payload.action == "care":
        command = "MODE:CARE"
    elif payload.action == "stop":
        command = "STOP"
    elif payload.action == "water":
        if state.get("pump_connected") is not True or state.get("mode") != "PLANT_CARE":
            raise HTTPException(409, "Watering requires an Arduino-confirmed pump configuration and Plant Care Mode.")
        command = "PUMP:1000"
    elif payload.action == "auto_off":
        command = "AUTO:OFF"
    elif payload.action == "auto_on":
        if state.get("pump_connected") is not True or state.get("mode") != "PLANT_CARE":
            raise HTTPException(409, "Automatic watering requires an Arduino-confirmed pump configuration and Plant Care Mode.")
        if not payload.calibrated or payload.threshold is None or not 1 <= payload.threshold <= 989:
            raise HTTPException(422, "Confirm real soil calibration and provide a threshold from 1 to 989 ADC.")
        command = f"AUTO:ON:{payload.threshold}"
    else:
        raise HTTPException(422, "Unsupported hardware action.")
    command_id = db.enqueue_hardware_command(command)
    return {"ok": True, "command_id": command_id, "command": command, "status": "PENDING"}



@app.get("/api/anomalies")
def anomalies():
    rows = db.get_all_readings(limit=2000)
    return {"items": detect_anomalies(rows)}


@app.get("/api/incident-replay")
def incident_replay(plant_id: int | None = None, limit: int = 500):
    """Return a bounded, factual replay bundle: readings, care events and detected anomalies."""
    limit = max(20, min(limit, 2000))
    recent = db.get_latest_readings(limit)
    rows = [{"id": r[0], "timestamp": r[1], "moisture": r[2], "light": r[3], "ir": r[4]} for r in reversed(recent)]
    profile = _profile(plant_id) if plant_id else None
    events = db.get_care_events(plant_id, limit=50) if plant_id else []
    return {
        "plant": _safe_profile_context(profile),
        "readings": rows,
        "care_events": events,
        "anomalies": detect_anomalies(rows),
        "record_count": len(rows),
        "note": "Replay combines recorded sensor readings with logged care events and rule-based anomaly flags. It does not infer unrecorded events.",
    }



@app.post("/api/change-summary")
async def change_summary(payload: PlantIdInput, _: bool = Depends(require_token)):
    profile = _profile(payload.plant_id) if payload.plant_id else None
    rows = db.get_all_readings(limit=2000)
    import pandas as pd
    frame = pd.DataFrame(rows)
    if frame.empty:
        summary = {"records": 0, "message": "No sensor history is available yet."}
    else:
        recent = frame.tail(1800)
        summary = {"records": len(recent), "moisture_first": recent.iloc[0].get("moisture"),
                   "moisture_latest": recent.iloc[-1].get("moisture"),
                   "light_first": recent.iloc[0].get("light"), "light_latest": recent.iloc[-1].get("light"),
                   "period_start": str(recent.iloc[0].get("timestamp")), "period_end": str(recent.iloc[-1].get("timestamp"))}
    result = await run_in_threadpool(summarize_plant_changes, _safe_profile_context(profile), summary,
        db.get_care_events(payload.plant_id, limit=10) if payload.plant_id else [], detect_anomalies(rows[-1000:]))
    db.save_ai_assessment(payload.plant_id, "daily_summary", result)
    return {"result": result, "summary": summary}


@app.get("/api/passport/{plant_id}")
def passport(plant_id: int, temperature: float | None = None, humidity: float | None = None):
    profile = _profile(plant_id)
    current = _readings()
    score = environmental_score_breakdown({"moisture": current.get("moisture"), "light": current.get("light"),
                                          "temperature": temperature, "humidity": humidity}, profile)
    return {"profile": profile, "latest_readings_raw": current, "environmental_suitability": score,
            "care_events": db.get_care_events(plant_id, limit=20)}
