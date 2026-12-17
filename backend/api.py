"""Local PHYTOGUARD API bridge for the Vercel-hosted static frontend.

Run alongside main.py: uvicorn backend.api:app --host 127.0.0.1 --port 8000
The Arduino serial port remains owned exclusively by main.py.
"""
from __future__ import annotations

import hmac
import csv
import re
import io
import json
import os
import uuid
from statistics import median
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from contextlib import asynccontextmanager

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from starlette.concurrency import run_in_threadpool

ROOT = Path(__file__).resolve().parents[1]
CROP_CAPTURE_REQUESTS = {}
load_dotenv(ROOT / ".env")

from backend import database as db  
from backend.plant_manager import environmental_score_breakdown  
from backend.weather import get_weather  
from backend.anomaly import detect_anomalies  
from ai.assistant import summarize_plant_changes  
from ai.assistant import (  
    analyze_plant_image, ask_plant_assistant, compare_plant_photos,
    create_rescue_plan, detect_plant_profile_parameters, assess_crop_image,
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
    watering_threshold_percent: float | None = 30
    watering_temp_min: float | None = None
    watering_temp_max: float | None = None
    watering_threshold_cold: float | None = None
    watering_threshold_hot: float | None = None
    watering_modifier_max: float | None = 1.25

    def validate_ranges(self):
        pairs = [(self.moisture_min, self.moisture_max), (self.light_min, self.light_max),
                 (self.temperature_min, self.temperature_max), (self.humidity_min, self.humidity_max)]
        for low, high in pairs:
            if low is not None and high is not None and high < low:
                raise HTTPException(422, "A target range maximum cannot be lower than its minimum.")
        for value in (self.watering_threshold_percent,self.watering_threshold_cold,self.watering_threshold_hot):
            if value is not None and not 5 <= value <= 90:
                raise HTTPException(422,"Watering moisture thresholds must be between 5% and 90%.")
        if self.watering_modifier_max is not None and not 0.75 <= self.watering_modifier_max <= 1.25:
            raise HTTPException(422,"Watering modifier must be between 0.75 and 1.25.")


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


class WateringApplyInput(BaseModel):
    threshold_percent: float | None = None
    decision: str = "accepted"


def _profile(plant_id: int | None):
    if plant_id is None:
        return None
    profile = db.get_plant_profile(plant_id)
    if not profile:
        raise HTTPException(404, "Plant profile not found.")
    return profile


def _readings(plant_id=None):
    rows = db.get_latest_readings(1,plant_id=plant_id)
    if not rows:
        return {"moisture": None, "light": None, "ir": None, "timestamp": None}
    row = rows[0]
    return {"id": row[0], "timestamp": row[1], "moisture": row[2], "light": row[3], "ir": row[4]}


def _safe_profile_context(profile):
    if not profile:
        return None
    keys = ("name", "species", "moisture_min", "moisture_max", "light_min", "light_max",
            "temperature_min", "temperature_max", "humidity_min", "humidity_max",
            "watering_threshold_percent", "watering_temp_min", "watering_temp_max",
            "watering_threshold_cold", "watering_threshold_hot", "watering_modifier_max")
    return {key: profile.get(key) for key in keys}


def _moisture_percent(raw, profile):
    wet, dry = profile.get("moisture_min"), profile.get("moisture_max")
    if raw is None or wet is None or dry is None or float(dry) <= float(wet):
        return None
    return max(0.0, min(100.0, (float(dry) - float(raw)) / (float(dry) - float(wet)) * 100))


def _moisture_percent_to_adc(percent, profile):
    wet, dry = profile.get("moisture_min"), profile.get("moisture_max")
    if wet is None or dry is None or float(dry) <= float(wet):
        raise HTTPException(422, "Set valid wet and dry moisture ADC calibration in the plant profile first.")
    threshold = round(float(dry) - (float(percent) / 100.0) * (float(dry) - float(wet)))
    if not 1 <= threshold <= 989:
        raise HTTPException(422, "The calibrated ADC threshold must be between 1 and 989. Check the plant profile calibration values.")
    return threshold


def _timestamp_epoch(value):
    try:
        stamp = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if stamp.tzinfo is None:
            stamp = stamp.replace(tzinfo=timezone.utc)
        return stamp.timestamp()
    except (ValueError, TypeError):
        return None


def _watering_prediction(plant_id, temperature=None, humidity=None):
    profile = _profile(plant_id)
    rows = db.get_all_readings(limit=20000,plant_id=plant_id)
    water_events = db.get_watering_events(plant_id, limit=500)
    water_times = [
        stamp for event in water_events
        if event.get("event_source") in {"manual", "automatic"}
        and (stamp := _timestamp_epoch(event.get("timestamp"))) is not None
    ]
    last_water_time = max(water_times) if water_times else None
    moisture_bins = {}
    for row in rows:
        raw = row.get("moisture")
        stamp = _timestamp_epoch(row.get("timestamp"))
        if raw is None or stamp is None or int(raw) >= 990:
            continue
        if last_water_time is not None and stamp <= last_water_time:
            continue
        moisture = _moisture_percent(raw, profile)
        if moisture is None:
            continue
        bucket = int(stamp // 900)  # 15-minute bins keep 2-second polling from dominating the fit.
        moisture_bins.setdefault(bucket, []).append(moisture)
    points = [(bucket * 900 + 450, median(values)) for bucket, values in sorted(moisture_bins.items())]
    base = float(profile.get("watering_threshold_percent") or 30)
    tmin = profile.get("watering_temp_min") if profile.get("watering_temp_min") is not None else profile.get("temperature_min")
    tmax = profile.get("watering_temp_max") if profile.get("watering_temp_max") is not None else profile.get("temperature_max")
    cold = float(profile.get("watering_threshold_cold") if profile.get("watering_threshold_cold") is not None else base)
    hot = float(profile.get("watering_threshold_hot") if profile.get("watering_threshold_hot") is not None else base)
    clamped_temp = temperature
    if temperature is not None and tmin is not None and tmax is not None and float(tmax) > float(tmin):
        ratio = max(0.0, min(1.0, (float(temperature)-float(tmin))/(float(tmax)-float(tmin))))
        base = cold + ratio * (hot-cold)
        clamped_temp = max(float(tmin), min(float(tmax), float(temperature)))
    if len(points) >= 4 and points[-1][0] > points[0][0]:
        recent = points[-min(80, len(points)):]
        xs = [p[0] / 3600 for p in recent]
        ys = [p[1] for p in recent]
        xm, ym = sum(xs)/len(xs), sum(ys)/len(ys)
        denom = sum((x-xm)**2 for x in xs)
        slope = sum((x-xm)*(y-ym) for x,y in zip(xs,ys))/denom if denom else 0
        depletion = max(0.0, -slope)
        # Walk-forward validation: fit only earlier points, then predict each later point.
        validation_errors = []
        persistence_errors = []
        validation_start = max(4, int(len(points) * 0.8))
        for index in range(validation_start, len(points)):
            history = points[max(0, index - 80):index]
            if len(history) < 4:
                continue
            hx = [point[0] / 3600 for point in history]
            hy = [point[1] for point in history]
            hxm, hym = sum(hx) / len(hx), sum(hy) / len(hy)
            hdenom = sum((x - hxm) ** 2 for x in hx)
            hslope = sum((x - hxm) * (y - hym) for x, y in zip(hx, hy)) / hdenom if hdenom else 0
            predicted = hym + hslope * (points[index][0] / 3600 - hxm)
            validation_errors.append(abs(points[index][1] - predicted))
            persistence_errors.append(abs(points[index][1] - history[-1][1]))
        mae = sum(validation_errors) / len(validation_errors) if validation_errors else None
        persistence_mae = sum(persistence_errors) / len(persistence_errors) if persistence_errors else None
        baseline_improvement = ((persistence_mae - mae) / persistence_mae * 100) if mae is not None and persistence_mae else None
        current = points[-1][1]
        hours = max(0.0, (current-base)/depletion) if depletion > 0 else None
        factor = 1.0 + min(0.25, max(0.0, depletion/20))
        if temperature is not None and tmax is not None and float(temperature) > float(tmax):
            factor = min(float(profile.get("watering_modifier_max") or 1.25), factor * 1.05)
        if humidity is not None and float(humidity) < 35:
            factor = min(float(profile.get("watering_modifier_max") or 1.25), factor * 1.05)
        if (temperature is not None and tmin is not None and float(temperature) < float(tmin)) or (humidity is not None and float(humidity) > 80):
            factor = max(0.75, factor * 0.9)
        return {"status":"ready", "samples":len(points), "depletion_rate":round(depletion,3),
                "hours_to_threshold":None if hours is None else round(hours,1),
                "suggested_threshold_percent":round(max(5,min(90,base)),1),
                "applied_threshold_percent":round(base,1), "water_factor":round(factor,2),
                "current_moisture_percent":round(points[-1][1],1), "mae_percent_points":None if mae is None else round(mae,2), "persistence_mae_percent_points":None if persistence_mae is None else round(persistence_mae,2), "baseline_improvement_percent":None if baseline_improvement is None else round(baseline_improvement,1), "validation_samples":len(validation_errors), "temperature":temperature,
                "bounded_temperature":clamped_temp, "temperature_out_of_range":bool(temperature is not None and ((tmin is not None and temperature<float(tmin)) or (tmax is not None and temperature>float(tmax)))), "humidity":humidity,
                "message":"Estimate uses 15-minute medians since the latest watering event; watering remains subject to Arduino safeguards."}
    return {"status":"learning", "samples":len(points), "depletion_rate":None, "hours_to_threshold":None,
            "suggested_threshold_percent":round(max(5,min(90,base)),1), "applied_threshold_percent":round(base,1),
            "water_factor":1.0, "current_moisture_percent":points[-1][1] if points else None, "mae_percent_points":None, "persistence_mae_percent_points":None, "baseline_improvement_percent":None, "validation_samples":0,
            "bounded_temperature":clamped_temp,"temperature_out_of_range":bool(temperature is not None and ((tmin is not None and temperature<float(tmin)) or (tmax is not None and temperature>float(tmax)))),
            "temperature":temperature,"humidity":humidity,"message":"Collect at least four 15-minute calibrated bins after the latest watering event to estimate depletion."}



@app.get("/api/health")
def health():
    
    return {"ok": True, "service": "PHYTOGUARD Local API", "version": app.version}


@app.get("/api/architecture-metrics")
def architecture_metrics(plant_id: int | None = None):
    if plant_id is not None:
        _profile(plant_id)
    return db.get_architecture_metrics(plant_id)


@app.get("/api/status")
def status():
    hardware = db.get_hardware_state()
    readings = _readings()
    profiles = db.get_plant_profiles()
    return {"hardware": hardware, "latest": readings, "profile_count": len(profiles),
            "database": "connected", "logger_hint": "Start python main.py to stream Arduino readings."}


@app.get("/api/readings")
def readings(limit: int = 300, plant_id: int | None = None, after_id: int = 0):
    limit = max(1, min(limit, 10000))
    if plant_id is not None: _profile(plant_id)
    rows = db.get_readings_after(after_id, limit, plant_id) if after_id > 0 else db.get_latest_readings(limit,plant_id=plant_id)
    items = [{"id": r[0], "timestamp": r[1], "moisture": r[2], "light": r[3], "ir": r[4]} for r in (rows if after_id > 0 else reversed(rows))]
    return {"items": items, "count": len(items)}


@app.get("/api/profiles")
def profiles():
    return {"items": db.get_plant_profiles()}


@app.post("/api/active-profile")
def set_active_profile(payload: dict, _: bool = Depends(require_token)):
    plant_id=payload.get("plant_id")
    if plant_id is not None:
        try: plant_id=int(plant_id)
        except (TypeError,ValueError): raise HTTPException(422,"Plant ID must be an integer or null.")
        _profile(plant_id)
    db.set_active_plant_id(plant_id)
    return {"active_plant_id":plant_id}


@app.get("/api/profiles/{plant_id}/watering-prediction")
def watering_prediction(plant_id: int, temperature: float | None = None, humidity: float | None = None):
    result = _watering_prediction(plant_id, temperature, humidity)
    db.initialize_database()
    latest_timestamp=_readings(plant_id).get("timestamp")
    with db.get_connection() as connection:
        previous=connection.execute("SELECT reading_timestamp,temperature,humidity FROM ml_watering_logs WHERE plant_id=? ORDER BY id DESC LIMIT 1",(plant_id,)).fetchone()
        if previous is None or (previous[0],previous[1],previous[2]) != (latest_timestamp,temperature,humidity):
            connection.execute("""INSERT INTO ml_watering_logs (plant_id,reading_timestamp,depletion_rate,hours_to_threshold,temperature,humidity,
                suggested_threshold,applied_threshold,water_factor,decision) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (plant_id,latest_timestamp,result["depletion_rate"],result["hours_to_threshold"],temperature,humidity,
                 result["suggested_threshold_percent"],result["applied_threshold_percent"],result["water_factor"],result["status"]))
    return result


@app.post("/api/profiles/{plant_id}/watering-prediction/apply")
def apply_watering_prediction(plant_id: int, payload: WateringApplyInput, _: bool = Depends(require_token)):
    profile = _profile(plant_id)
    prediction = _watering_prediction(plant_id)
    threshold = payload.threshold_percent if payload.threshold_percent is not None else prediction["suggested_threshold_percent"]
    if not 5 <= threshold <= 90:
        raise HTTPException(422, "Moisture threshold must be between 5% and 90%.")
    threshold_adc = _moisture_percent_to_adc(threshold, profile)
    with db.get_connection() as connection:
        connection.execute("UPDATE plant_profiles SET watering_threshold_percent=?,updated_at=CURRENT_TIMESTAMP WHERE id=?", (threshold,plant_id))
        connection.execute("""INSERT INTO ml_watering_logs (plant_id,reading_timestamp,depletion_rate,hours_to_threshold,temperature,humidity,
            suggested_threshold,applied_threshold,water_factor,decision) VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (plant_id,_readings(plant_id).get("timestamp"),prediction["depletion_rate"],prediction["hours_to_threshold"],prediction["temperature"],prediction["humidity"],
             prediction["suggested_threshold_percent"],threshold,prediction["water_factor"],payload.decision[:80]))
    db.log_care_event(plant_id,"Watering threshold updated",f"{payload.decision}: {threshold:.1f}% threshold; depletion {prediction['depletion_rate']}%/hour; water factor {prediction['water_factor']}.")
    return {"ok":True,"applied_threshold_percent":threshold,"threshold_adc":threshold_adc,"prediction":prediction,
            "note":"Threshold saved. Firmware safety controls remain authoritative; this does not start the pump."}


@app.get("/api/profiles/{plant_id}/csv")
def list_profile_csv(plant_id: int):
    profile = _profile(plant_id)
    folder = ROOT / "data" / "profile_csv"
    items = []
    if folder.exists():
        for p in sorted(folder.glob("*.csv")):
            match=re.search(r"_p(\d+)_",p.name)
            owner=int(match.group(1)) if match else None
            items.append({"filename":p.name,"selected":p.name == profile.get("selected_csv"),"plant_id":owner})
    return {"items":items,"selected":profile.get("selected_csv") or ""}


@app.post("/api/profiles/{plant_id}/csv/select")
def select_profile_csv(plant_id: int, payload: dict, _: bool = Depends(require_token)):
    profile = _profile(plant_id)
    filename = str(payload.get("filename", "")).strip()
    if not filename:
        raise HTTPException(422,"CSV filename is required.")
    if Path(filename).name != filename or not filename.lower().endswith(".csv"):
        raise HTTPException(422,"Choose a valid CSV filename.")
    folder = ROOT / "data" / "profile_csv"
    folder.mkdir(parents=True,exist_ok=True)
    path = folder / filename
    owner = re.search(r"_p(\d+)_",filename)
    if owner and int(owner.group(1)) != plant_id and payload.get("confirm_cross_profile") is not True:
        raise HTTPException(409,"This CSV belongs to another plant profile. Confirm to link it anyway.")
    if not path.exists():
        if owner:
            raise HTTPException(404,"CSV file not found.")
        safe = re.sub(r"[^a-z0-9]+","_",profile["name"].lower()).strip("_") or "plant"
        filename = f"saploguard_{safe}_p{plant_id}_{datetime.now().strftime('%Y-%m-%d')}.csv"
        path = folder / filename
        if not path.exists():
            fields=["timestamp","plant_id","plant_name","moisture_raw_adc","moisture_percent","light","ir","calibration_wet_adc","calibration_dry_adc"]
            with path.open("w",newline="",encoding="utf-8") as f: csv.writer(f).writerow(fields)
    with db.get_connection() as connection:
        connection.execute("UPDATE plant_profiles SET selected_csv=?,updated_at=CURRENT_TIMESTAMP WHERE id=?",(filename,plant_id))
    return {"filename":filename,"selected":True}


@app.get("/api/profiles/{plant_id}/csv/download")
def download_profile_csv(plant_id: int):
    profile=_profile(plant_id)
    filename=profile.get("selected_csv")
    if not filename:
        raise HTTPException(404,"Select or create a CSV for this plant first.")
    path=ROOT/"data"/"profile_csv"/Path(filename).name
    if not path.exists():
        raise HTTPException(404,"Selected CSV file is missing.")
    exported=set()
    try:
        with path.open("r",newline="",encoding="utf-8") as existing:
            exported={row[0] for row in list(csv.reader(existing))[1:] if row}
    except (OSError,csv.Error):
        pass
    if path.stat().st_size < 180 or db.get_all_readings(limit=1,plant_id=plant_id):
        with path.open("a",newline="",encoding="utf-8") as f:
            writer=csv.writer(f)
            for reading in db.get_all_readings(limit=10000,plant_id=plant_id):
                if reading.get("timestamp") in exported: continue
                writer.writerow([reading.get("timestamp"),plant_id,profile["name"],reading.get("moisture"),
                    _moisture_percent(reading.get("moisture"),profile),reading.get("light"),reading.get("ir"),
                    profile.get("moisture_min"),profile.get("moisture_max")])
    return StreamingResponse(path.open("rb"),media_type="text/csv",headers={"Content-Disposition":f'attachment; filename="{path.name}"'})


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
    current = _readings(plant_id)
    score_readings = {"moisture": current.get("moisture"), "light": current.get("light"),
                      "temperature": temperature, "humidity": humidity}
    score = environmental_score_breakdown(score_readings, profile) if profile else None
    reading_columns = ("id", "timestamp", "moisture", "light", "ir")
    recent_readings = [
        dict(zip(reading_columns, row))
        for row in db.get_latest_readings(limit=1000,plant_id=plant_id)
    ]
    overview_anomalies=detect_anomalies(recent_readings)[-8:]
    db.save_anomaly_events(overview_anomalies,plant_id)
    return {
        "latest": current,
        "hardware": db.get_hardware_state(),
        "profile": profile,
        "score": score,
        "care_events": db.get_care_events(plant_id, limit=10) if plant_id else [],
        "hardware_commands": db.get_recent_hardware_commands(8),
        "watering_events": db.get_watering_events(plant_id, 8),
        "anomalies": overview_anomalies,
        "assessments": db.get_ai_assessments(plant_id, limit=6) if plant_id else [],
        "watering_prediction": watering_prediction(plant_id, temperature, humidity) if plant_id else None,
        "latest_crop_alert": db.get_crop_alerts(plant_id,limit=1,active_only=True)[0] if plant_id else None,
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
    current = _readings(payload.plant_id)
    history = db.get_care_events(payload.plant_id, limit=8) if payload.plant_id else []
    answer = await run_in_threadpool(ask_plant_assistant, payload.question.strip(),
        _safe_profile_context(profile), current, payload.weather or {}, history)
    if answer:
        db.save_ai_assessment(payload.plant_id, "assistant", answer)
    return {"answer": answer or "The AI returned no displayable text. Please try again."}


@app.post("/api/crop-capture-requests")
def request_crop_capture(payload: PlantIdInput, _: bool = Depends(require_token)):
    _profile(payload.plant_id)
    request_id = uuid.uuid4().hex
    CROP_CAPTURE_REQUESTS[request_id] = {"id": request_id, "plant_id": payload.plant_id, "status": "pending", "created_at": datetime.now(timezone.utc).isoformat()}
    return CROP_CAPTURE_REQUESTS[request_id]


@app.get("/api/crop-capture-requests/next")
def next_crop_capture(plant_id: int, _: bool = Depends(require_token)):
    for request in CROP_CAPTURE_REQUESTS.values():
        if request["plant_id"] == plant_id and request["status"] == "pending":
            request["status"] = "claimed"
            return request
    return {"id": None}


@app.post("/api/crop-snapshots")
async def create_crop_snapshot(
    plant_id: int = Form(...),
    image: UploadFile = File(...),
    temperature: float | None = Form(None),
    humidity: float | None = Form(None),
    capture_request_id: str | None = Form(None),
    _: bool = Depends(require_token),
):
    profile = _profile(plant_id)
    image_bytes, mime_type = await _read_image(image)
    latest = _readings(plant_id)
    sensor_context = {
        "timestamp": latest.get("timestamp"),
        "moisture_raw_adc": latest.get("moisture"),
        "moisture_percent": _moisture_percent(latest.get("moisture"), profile),
        "light_adc": latest.get("light"),
        "fire_sensor": latest.get("ir"),
    }
    weather_context = {"temperature_c": temperature, "humidity_percent": humidity,
                       "source": "outdoor weather; may differ from crop conditions"}
    history = db.get_care_events(plant_id, limit=8)
    assessment = await run_in_threadpool(
        assess_crop_image, image_bytes, mime_type, _safe_profile_context(profile),
        sensor_context, weather_context, history,
    )

    snapshot_folder = ROOT / "data" / "crop_snapshots"
    snapshot_folder.mkdir(parents=True, exist_ok=True)
    extension = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}[mime_type]
    image_name = f"plant-{plant_id}-{uuid.uuid4().hex}{extension}"
    image_path = snapshot_folder / image_name
    image_path.write_bytes(image_bytes)

    severity = assessment["severity"]
    alert_action = "none"
    hardware_command_id = None
    if severity == "minor":
        alert_action = "dashboard_flag"
    elif severity == "major":
        hardware = db.get_hardware_state()
        if hardware.get("arduino_connected"):
            try:
                hardware_command_id = db.enqueue_hardware_command("BUZZER:MAJOR")
                alert_action = "buzzer_triggered"
            except ValueError:
                alert_action = "dashboard_flag_buzzer_unavailable"
        else:
            alert_action = "dashboard_flag_buzzer_offline"

    assessment_json = json.dumps(assessment, ensure_ascii=False)
    snapshot_id = db.save_crop_snapshot(
        plant_id, str(image_path), json.dumps(sensor_context), json.dumps(weather_context),
        assessment_json, severity, alert_action,
    )
    db.save_ai_assessment(plant_id, "crop_snapshot", assessment_json)
    alert_id = None
    if severity in ("minor", "major"):
        alert_id = db.save_crop_alert(
            snapshot_id, plant_id, severity, assessment["condition"], alert_action, hardware_command_id,
        )
        event_name = "Crop Issue Detected (Major)" if severity == "major" else "Crop Issue Detected (Minor)"
        db.log_care_event(plant_id, event_name, assessment["condition"])

    return {
        "snapshot_id": snapshot_id,
        "plant_id": plant_id,
        "timestamp": datetime.now().astimezone().isoformat(timespec="seconds"),
        "image_url": f"/api/crop-snapshots/{snapshot_id}/image",
        "sensor_snapshot": sensor_context,
        "weather_snapshot": weather_context,
        "assessment": assessment,
        "alert_id": alert_id,
        "alert_action": alert_action,
    }


@app.get("/api/crop-snapshots")
def list_crop_snapshots(plant_id: int, limit: int = 50):
    _profile(plant_id)
    limit = max(1, min(limit, 200))
    items = db.get_crop_snapshots(plant_id, limit)
    for item in items:
        item["image_url"] = f"/api/crop-snapshots/{item['id']}/image"
        item["sensor_snapshot"] = json.loads(item["sensor_snapshot"])
        item["weather_snapshot"] = json.loads(item["weather_snapshot"])
        item["assessment"] = json.loads(item["assessment"])
    return {"items": items}


@app.get("/api/crop-snapshots/{snapshot_id}/image")
def crop_snapshot_image(snapshot_id: int):
    with db.get_connection() as connection:
        row = connection.execute("SELECT image_path FROM crop_snapshots WHERE id=?", (snapshot_id,)).fetchone()
    if not row:
        raise HTTPException(404, "Snapshot not found.")
    image_path = Path(row["image_path"]).resolve()
    if image_path.parent != (ROOT / "data" / "crop_snapshots").resolve() or not image_path.is_file():
        raise HTTPException(404, "Snapshot image is unavailable.")
    return FileResponse(image_path)


@app.delete("/api/crop-snapshots/{snapshot_id}")
def delete_crop_snapshot(snapshot_id: int, _: bool = Depends(require_token)):
    image_name = db.delete_crop_snapshot(snapshot_id)
    if not image_name:
        raise HTTPException(404, "Snapshot not found.")
    image_path = Path(image_name).resolve()
    if image_path.parent == (ROOT / "data" / "crop_snapshots").resolve():
        image_path.unlink(missing_ok=True)
    return {"deleted": True, "id": snapshot_id}


@app.get("/api/crop-alerts")
def crop_alerts(plant_id: int, active_only: bool = False, limit: int = 50):
    _profile(plant_id)
    return {"items": db.get_crop_alerts(plant_id, max(1, min(limit, 200)), active_only)}


@app.post("/api/crop-alerts/{alert_id}/acknowledge")
def acknowledge_crop_alert(alert_id: int, _: bool = Depends(require_token)):
    alert = db.get_crop_alert(alert_id)
    if not alert:
        raise HTTPException(404, "Crop alert not found.")
    if alert["status"] == "active" and alert["severity"] == "major":
        other_major_alerts = [item for item in db.get_crop_alerts(active_only=True, limit=200)
                              if item["id"] != alert_id and item["severity"] == "major"]
        command = "BUZZER:MAJOR" if other_major_alerts else "BUZZER:SILENCE"
        if db.get_hardware_state().get("arduino_connected"):
            db.enqueue_hardware_command(command)
    acknowledged = db.acknowledge_crop_alert(alert_id)
    db.log_care_event(alert["plant_id"], "Crop alert acknowledged", f"{alert['severity'].title()} crop alert #{alert_id} acknowledged.")
    return {"item": acknowledged}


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
    events=db.get_care_events(plant_id, limit=100)
    anomalies=db.get_anomaly_events(plant_id,limit=100)
    events.extend({"id":f"anomaly-{item['id']}","plant_id":plant_id,"event_type":f"Sensor anomaly · {item['sensor']}",
                   "notes":item["message"],"timestamp":item["timestamp"]} for item in anomalies)
    events.sort(key=lambda item:item.get("timestamp", ""),reverse=True)
    return {"items":events[:150]}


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
    elif payload.action == "buzzer_silence":
        command = "BUZZER:SILENCE"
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
    items=detect_anomalies(rows)
    db.save_anomaly_events(items)
    return {"items": items}


@app.get("/api/incident-replay")
def incident_replay(plant_id: int | None = None, limit: int = 500):
    """Return a bounded, factual replay bundle: readings, care events and detected anomalies."""
    limit = max(20, min(limit, 2000))
    recent = db.get_latest_readings(limit,plant_id=plant_id)
    rows = [{"id": r[0], "timestamp": r[1], "moisture": r[2], "light": r[3], "ir": r[4]} for r in reversed(recent)]
    replay_anomalies=detect_anomalies(rows)
    db.save_anomaly_events(replay_anomalies,plant_id)
    profile = _profile(plant_id) if plant_id else None
    events = db.get_care_events(plant_id, limit=50) if plant_id else []
    with db.get_connection() as connection:
        decisions=connection.execute("SELECT timestamp,plant_id,depletion_rate,hours_to_threshold,temperature,humidity,suggested_threshold,applied_threshold,water_factor,decision FROM ml_watering_logs WHERE (? IS NULL OR plant_id=?) ORDER BY datetime(timestamp) DESC LIMIT 50",(plant_id,plant_id)).fetchall()
    return {
        "plant": _safe_profile_context(profile),
        "readings": rows,
        "care_events": events,
        "watering_decisions": [dict(row) for row in decisions],
        "crop_alerts": db.get_crop_alerts(plant_id, limit=50),
        "crop_snapshots": db.get_crop_snapshots(plant_id, limit=50) if plant_id else [],
        "anomalies": replay_anomalies,
        "saved_anomalies": db.get_anomaly_events(plant_id,limit=100),
        "watering_events": db.get_watering_events(plant_id,limit=100),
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
    current = _readings(plant_id)
    score = environmental_score_breakdown({"moisture": current.get("moisture"), "light": current.get("light"),
                                          "temperature": temperature, "humidity": humidity}, profile)
    snapshots=db.get_crop_snapshots(plant_id,limit=12)
    for snapshot in snapshots:
        snapshot["sensor_snapshot"]=json.loads(snapshot["sensor_snapshot"])
        snapshot["weather_snapshot"]=json.loads(snapshot["weather_snapshot"])
        snapshot["assessment"]=json.loads(snapshot["assessment"])
        snapshot["image_url"]=f"/api/crop-snapshots/{snapshot['id']}/image"
    return {"profile": profile, "latest_readings_raw": current, "environmental_suitability": score,
            "care_events": db.get_care_events(plant_id, limit=20),
            "crop_snapshots": snapshots,
            "crop_alerts": db.get_crop_alerts(plant_id, limit=20),
            "watering_events": db.get_watering_events(plant_id,limit=50),
            "anomaly_events": db.get_anomaly_events(plant_id,limit=50)}
