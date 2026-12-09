import json
import os
import sys
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

import pandas as pd
import plotly.express as px
import streamlit as st
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

from backend import database as db
from backend.anomaly import detect_anomalies
from backend.plant_manager import create_profile, environmental_score, environmental_score_breakdown, list_profiles
from backend.weather import get_weather
from ai.assistant import (analyze_plant_image, ask_plant_assistant, compare_plant_photos, create_rescue_plan, summarize_plant_changes, detect_plant_profile_parameters)

st.set_page_config(page_title="PHYTOGUARD | Plant Intelligence", page_icon="🌿", layout="wide")
db.initialize_database()
db.initialize_hardware_tables()
hardware_state = db.get_hardware_state()

THEME = "Cream / Cocoa"
IS_DARK = False
PLOT_TEMPLATE = "phytoguard_cream"

import plotly.io as pio
_cream_template = pio.templates["plotly_white"]
_cream_template.layout.paper_bgcolor = "#F5EFE5"
_cream_template.layout.plot_bgcolor = "#FBF8F2"
_cream_template.layout.font.color = "#49382D"
_cream_template.layout.colorway = ["#80583F", "#B17A55", "#6E8790", "#C49A62", "#8C9875", "#A66B58"]
_cream_template.layout.xaxis.gridcolor = "#E7DED1"
_cream_template.layout.yaxis.gridcolor = "#E7DED1"
_cream_template.layout.xaxis.zerolinecolor = "#D3C4B3"
_cream_template.layout.yaxis.zerolinecolor = "#D3C4B3"
_cream_template.layout.legend.bgcolor = "rgba(251,248,242,0.88)"
pio.templates["phytoguard_cream"] = _cream_template

CREAM_CSS = r"""
@import url('https://fonts.googleapis.com/css2?family=DM+Mono:wght@400;500&family=Manrope:wght@400;500;600;700;800&display=swap');
:root{color-scheme:light;--bg:#F5EFE5;--bg2:#EEE5D8;--sidebar:#EDE3D5;--panel:#FBF8F2;--panel2:#F3EBDD;--panel3:#E9DDCC;--line:#D8C8B6;--line2:#BDA993;--text:#382A23;--muted:#756457;--accent:#80583F;--accent2:#A47758;--terracotta:#B56E51;--olive:#7E896C;--blue:#71858A}
html,body,[class*="css"]{font-family:'Manrope',sans-serif}
.stApp{background:radial-gradient(ellipse at 88% 0%,rgba(190,151,111,.16),transparent 34rem),radial-gradient(ellipse at 4% 70%,rgba(126,137,108,.07),transparent 36rem),linear-gradient(135deg,#F7F2E9,#F0E7DA 78%);color:var(--text)}
[data-testid="stHeader"]{background:rgba(245,239,229,.94);backdrop-filter:blur(14px);border-bottom:1px solid #D8C8B6;height:2.8rem}
[data-testid="stToolbar"]{right:1rem}
[data-testid="stSidebar"]{background:linear-gradient(180deg,#F0E7DA,#E9DECF);border-right:1px solid #D1C0AC}
[data-testid="stSidebar"]>div:first-child{padding:1.05rem .85rem 1.25rem}
.block-container{max-width:1480px;padding-top:2.35rem;padding-bottom:2.35rem}
h1,h2,h3,h4,p,label,span{color:var(--text)}
h1{font-size:2.25rem!important;letter-spacing:-.055em!important;font-weight:800!important;line-height:1.08!important}
h2{font-size:1.3rem!important;letter-spacing:-.035em!important;font-weight:750!important}
h3{font-size:1rem!important;letter-spacing:-.02em!important;font-weight:750!important}
p{line-height:1.48}
[data-testid="stMetric"]{background:linear-gradient(145deg,#FFFCF7,#F1E7D9);border:1px solid #D5C3AF;border-radius:11px;padding:12px 14px;box-shadow:0 3px 10px rgba(77,54,37,.055)}
[data-testid="stMetricLabel"] p{color:#766456!important;font:650 .64rem 'DM Mono',monospace;letter-spacing:.075em;text-transform:uppercase}
[data-testid="stMetricValue"]{color:#382A23!important;font-size:1.72rem;font-weight:800;letter-spacing:-.05em}
[data-testid="stMetricDelta"]{font-family:'DM Mono',monospace;font-size:.7rem}
[data-testid="stVerticalBlockBorderWrapper"]{border:1px solid #D6C5B2!important;border-radius:11px!important;background:linear-gradient(145deg,rgba(255,252,247,.98),rgba(245,237,225,.98))}
div[data-testid="stForm"],div[data-testid="stExpander"]{background:#F8F2E9;border:1px solid #D6C5B2;border-radius:10px}
[data-testid="stExpander"] summary{color:#49382D!important}
.stButton button,.stDownloadButton button{min-height:2.25rem;padding:.38rem .82rem;border-radius:7px;border:1px solid #BDA993;background:#E9DDCC;color:#49382D;font-family:'Manrope',sans-serif;font-size:.83rem;font-weight:700;box-shadow:0 1px 3px rgba(77,54,37,.07);transition:background .16s ease,border-color .16s ease,box-shadow .16s ease,transform .16s ease}
.stButton button[kind="primary"]{background:linear-gradient(135deg,#80583F,#68452F);border-color:#68452F;color:#FFF9F1;box-shadow:0 3px 9px rgba(104,69,47,.16)}
.stButton button:hover,.stDownloadButton button:hover{background:#E0D0BD;border-color:#A88F76;color:#382A23;transform:translateY(-1px);box-shadow:0 4px 10px rgba(77,54,37,.10)}
.stButton button[kind="primary"]:hover{background:linear-gradient(135deg,#93694D,#795237);border-color:#795237;color:#fffaf3}
.stButton button:active,.stDownloadButton button:active{transform:translateY(0);box-shadow:none}
.stButton button:focus-visible,.stDownloadButton button:focus-visible{outline:2px solid rgba(128,88,63,.5);outline-offset:2px}
.stButton button:disabled{opacity:.48;background:#E9E1D6;color:#8D7C6D;border-color:#D6C9B9;box-shadow:none;transform:none}
[data-baseweb="input"] input,[data-baseweb="textarea"] textarea,[data-baseweb="select"]>div{background:#FFFCF7!important;color:#382A23!important;border-color:#CDBBA7!important;border-radius:7px!important}
[data-baseweb="input"] input:focus,[data-baseweb="textarea"] textarea:focus{border-color:#80583F!important;box-shadow:0 0 0 2px rgba(128,88,63,.12)!important}
[data-baseweb="popover"],[data-baseweb="menu"],[role="listbox"]{background:#FFFCF7!important;border:1px solid #CDBBA7!important}
[data-testid="stDataFrame"],[data-testid="stTable"]{border:1px solid #D6C5B2;border-radius:9px;overflow:hidden}
[data-testid="stPlotlyChart"]{border:1px solid #D6C5B2;border-radius:10px;overflow:hidden;background:#FBF8F2}
[data-testid="stCaptionContainer"] p,.small-muted{color:#796A5D!important}
[data-testid="stWidgetLabel"] p{color:#625044!important}
[data-testid="stAlert"]{border-radius:9px;border-width:1px;background:#F4EBDD;color:#49382D}
hr{border:0;border-top:1px solid #D7C7B5;margin:.85rem 0;opacity:1}
.pg-brand{display:flex;align-items:center;gap:9px;padding:0 2px 13px;border-bottom:1px solid #D0BEAA;margin-bottom:14px}
.pg-mark{width:32px;height:32px;border:1px solid #80583F;border-radius:9px;display:grid;place-items:center;font-size:14px;font-weight:800;color:#FFF8EF;background:linear-gradient(145deg,#986F50,#694A35);box-shadow:0 2px 7px rgba(104,69,47,.15)}
.pg-word{font-size:14px;font-weight:850;letter-spacing:.14em;color:#382A23}
.pg-word i{color:#A66B4E;font-style:normal}
.pg-kicker{color:#796A5D;font:600 10px 'DM Mono',monospace;letter-spacing:.12em;text-transform:uppercase}
.pg-eyebrow{color:#8A6045;font:700 10px 'DM Mono',monospace;letter-spacing:.15em;text-transform:uppercase}
.pg-time{color:#796A5D;font:400 10px 'DM Mono',monospace;letter-spacing:.04em}
[data-testid="stSidebar"] [data-testid="stRadio"]>div{gap:.18rem}
[data-testid="stSidebar"] [data-testid="stRadio"] label{position:relative;display:flex;align-items:center;min-height:2.35rem;padding:.44rem .68rem .44rem .82rem;border-radius:7px;border:1px solid transparent;background:transparent;transition:all .16s ease}
[data-testid="stSidebar"] [data-testid="stRadio"] label>div:first-child{display:none!important}
[data-testid="stSidebar"] [data-testid="stRadio"] label input{position:absolute;opacity:0;width:1px;height:1px}
[data-testid="stSidebar"] [data-testid="stRadio"] label p{font-size:.82rem;font-weight:600;color:#6F5E50;letter-spacing:-.01em;margin:0}
[data-testid="stSidebar"] [data-testid="stRadio"] label:hover{background:rgba(128,88,63,.065);border-color:rgba(128,88,63,.15)}
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked){background:linear-gradient(90deg,rgba(128,88,63,.16),rgba(128,88,63,.055));border-color:rgba(128,88,63,.24);box-shadow:inset 2px 0 0 #80583F}
[data-testid="stSidebar"] [data-testid="stRadio"] label:has(input:checked) p{color:#382A23!important;font-weight:800}
[data-testid="stSidebar"] [data-testid="stRadio"] label:focus-within{outline:2px solid rgba(128,88,63,.35);outline-offset:2px}
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p{color:#756456!important;font:700 .62rem 'DM Mono',monospace;letter-spacing:.12em;text-transform:uppercase}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p{color:#655447}
[data-testid="stSidebar"] hr{border-top-color:#D0BEAA}
::selection{background:rgba(128,88,63,.22);color:#382A23}
"""
st.markdown(f"<style>{CREAM_CSS}</style>", unsafe_allow_html=True)


def format_ist_timestamp(value):
    if not value:
        return "—"
    try:
        parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=ZoneInfo("UTC"))
        return parsed.astimezone(ZoneInfo("Asia/Kolkata")).strftime("%d %b %Y · %I:%M:%S %p IST")
    except (TypeError, ValueError):
        return str(value)


def latest_frame(limit=1200):
    rows = db.get_latest_readings(limit)
    if not rows:
        return pd.DataFrame(columns=["timestamp", "moisture", "light", "ir"])
    frame = pd.DataFrame(rows, columns=["id", "timestamp", "moisture", "light", "ir"])
    frame["timestamp"] = pd.to_datetime(frame["timestamp"], errors="coerce", utc=True).dt.tz_convert("Asia/Kolkata")
    return frame.dropna(subset=["timestamp"]).sort_values("timestamp")


def current_readings(frame, weather=None):
    if frame.empty:
        values = {"moisture": None, "light": None, "ir": None}
    else:
        row = frame.iloc[-1]
        values = {key: (None if pd.isna(row.get(key)) else int(row[key])) for key in ("moisture", "light", "ir")}
    weather = weather or {}
    values["temperature"] = weather.get("temperature_c")
    values["humidity"] = weather.get("humidity_percent")
    values["weather_source"] = weather.get("source")
    values["weather_time"] = weather.get("time")
    return values


def calibrated_moisture_percent(raw_adc, profile):
    """Convert this project's inverted resistive ADC polarity to 0-100% (wet to dry)."""
    if raw_adc is None or not profile:
        return None
    wet_adc, dry_adc = profile.get("moisture_min"), profile.get("moisture_max")
    if wet_adc is None or dry_adc is None or float(dry_adc) <= float(wet_adc):
        return None
    percent = (float(dry_adc) - float(raw_adc)) / (float(dry_adc) - float(wet_adc)) * 100.0
    return round(max(0.0, min(100.0, percent)), 1)


def light_safe(value):
    return value if value is not None else "—"


def relative_percent_delta(current, previous):
    if current is None or previous is None:
        return "—"
    try:
        current, previous = float(current), float(previous)
    except (TypeError, ValueError):
        return "—"
    if previous == 0:
        return "0.0%"
    return f"{((current - previous) / abs(previous)) * 100.0:+.1f}%"


def profile_context(profile):
    return {k: profile.get(k) for k in ("name", "species", "moisture_min", "moisture_max", "light_min", "light_max", "temperature_min", "temperature_max", "humidity_min", "humidity_max")}


def reading_change_summary(frame, profile=None):
    if frame.empty:
        return {"records": 0, "message": "No sensor history is available yet."}
    recent = frame.tail(1800)
    first, last = recent.iloc[0], recent.iloc[-1]
    result = {"records": int(len(recent))}
    for key in ("moisture", "light"):
        values = pd.to_numeric(recent[key], errors="coerce").dropna()
        first_value = None if pd.isna(first[key]) else float(first[key])
        latest_value = None if pd.isna(last[key]) else float(last[key])
        result[key] = {
            "first": first_value, "latest": latest_value,
            "minimum": None if values.empty else float(values.min()),
            "maximum": None if values.empty else float(values.max()),
            "relative_change": relative_percent_delta(latest_value, first_value),
        }
    first_moisture = calibrated_moisture_percent(result["moisture"]["first"], profile)
    latest_moisture = calibrated_moisture_percent(result["moisture"]["latest"], profile)
    result["moisture_percent"] = {
        "first": first_moisture, "latest": latest_moisture,
        "relative_change": relative_percent_delta(latest_moisture, first_moisture),
    }
    result["period_start"] = str(recent.iloc[0]["timestamp"])
    result["period_end"] = str(recent.iloc[-1]["timestamp"])
    return result


def render_plant_passport(profile, readings, score_data):
    st.subheader("Digital Plant Passport")
    st.caption("A portable summary of this plant's identity, configured care targets and latest recorded conditions.")
    left, right = st.columns([1.2, 1])
    with left:
        st.markdown(f"## 🌿 {profile['name']}")
        st.write(profile.get("species") or "Species not recorded")
        if profile.get("location"):
            st.write(f"**Location:** {profile['location']}")
        st.metric("Environmental suitability", "Not configured" if score_data["score"] is None else f"{score_data['score']}/100")
        show_reading_metrics(readings, profile)
    with right:
        st.markdown("**Configured care ranges**")
        target_rows = []
        for label, low, high, unit in [
            ("Moisture", "moisture_min", "moisture_max", "raw ADC"),
            ("Light", "light_min", "light_max", "raw ADC"),
            ("Temperature", "temperature_min", "temperature_max", "°C"),
            ("Humidity", "humidity_min", "humidity_max", "%"),
        ]:
            if profile.get(low) is not None and profile.get(high) is not None:
                target_rows.append({"Factor": label, "Target": f"{profile[low]}–{profile[high]} {unit}"})
        if target_rows:
            st.dataframe(pd.DataFrame(target_rows), hide_index=True, use_container_width=True)
        else:
            st.info("No target ranges configured yet.")
    passport = {
        "passport_version": 1, "plant_id": profile["id"], "name": profile["name"],
        "species": profile.get("species"), "location": profile.get("location"),
        "care_targets": {k: profile.get(k) for k in (
            "moisture_min", "moisture_max", "light_min", "light_max",
            "temperature_min", "temperature_max", "humidity_min", "humidity_max"
        )},
        "latest_readings_raw": readings,
        "environmental_suitability_score": score_data["score"],
        "score_explanation": score_data["explanation"],
    }
    st.download_button("Download plant passport (JSON)", json.dumps(passport, indent=2, default=str),
                       file_name=f"plant_passport_{profile['id']}.json", mime="application/json")
    public_url = os.getenv("PHYTOGUARD_PUBLIC_URL", "").strip().rstrip("/")
    if public_url:
        try:
            import qrcode
            from io import BytesIO
            qr = qrcode.make(f"{public_url}/?plant_id={profile['id']}")
            buffer = BytesIO()
            qr.save(buffer, format="PNG")
            st.image(buffer.getvalue(), caption="Scan to open this plant's live passport")
            st.caption("The URL must be reachable by the visitor's device, for example through the same Wi-Fi network.")
        except ImportError:
            st.info("Install `qrcode[pil]` to display a scannable passport QR.")
    else:
        st.info("Set PHYTOGUARD_PUBLIC_URL in .env to a dashboard URL reachable by visitors to enable the live QR. The JSON passport is available meanwhile.")


def show_reading_metrics(readings, profile=None):
    cols = st.columns(4)
    moisture_pct = calibrated_moisture_percent(readings.get("moisture"), profile)
    moisture_display = f"{moisture_pct:.1f}%" if moisture_pct is not None else "—"
    moisture_help = "Calibrated from your profile's wet (minimum ADC) and dry (maximum ADC) references." if moisture_pct is not None else "Set wet/dry ADC calibration limits in the active plant profile."
    light = readings.get("light")
    temp = readings.get("temperature")
    humidity = readings.get("humidity")
    cols[0].metric("Soil moisture", moisture_display, "Calibrated" if moisture_pct is not None else "Needs calibration", help=moisture_help)
    cols[1].metric("Temperature · outdoor", "—" if temp is None else f"{float(temp):.1f} °C", "Weather context" if temp is not None else "Fetch in Monitoring")
    cols[2].metric("Humidity · outdoor", "—" if humidity is None else f"{float(humidity):.1f}%", "Weather context" if humidity is not None else "Fetch in Monitoring")
    cols[3].metric("Light level", "—" if light is None else f"{light} ADC", "LDR raw reading" if light is not None else "No reading")
    if temp is not None or humidity is not None:
        st.caption("Temperature and humidity are outdoor weather context from Open-Meteo, not direct measurements at the plant. They are included in the overview after fetching them in Monitoring.")


with st.sidebar:
    st.markdown("<div class='pg-brand'><div class='pg-mark'>P</div><div><div class='pg-word'>PHYTOGUARD<i>.</i></div><div class='pg-kicker'>PLANT INTELLIGENCE</div></div></div>", unsafe_allow_html=True)
    page = st.radio("Workspace", ["Overview", "Monitoring", "Watering Control", "Plant Profiles", "PHYTOCARE", "AI Hub", "Plant Passport", "Settings"], label_visibility="visible")
    st.markdown("<div style='height:14px'></div>", unsafe_allow_html=True)
    st.markdown("<div class='pg-kicker'>ARDUINO STATUS</div>", unsafe_allow_html=True)
    st.caption("● Connected" if hardware_state.get("arduino_connected") else "○ Logger / Arduino offline")
    if hardware_state.get("pump_connected") is True:
        st.caption("Pump: connected (Arduino confirmed)")
    elif hardware_state.get("pump_connected") is False:
        st.caption("Pump: configured disconnected")
    else:
        st.caption("Pump: awaiting Arduino configuration")
    mode = hardware_state.get("mode", "UNKNOWN")

profiles = list_profiles()
profile_names = {f"{p['name']} — {p.get('species') or 'Species not set'} (ID {p['id']})": p for p in profiles}
query_plant_id = st.query_params.get("plant_id")
options = ["No plant selected"] + list(profile_names)
default_label = next((label for label, item in profile_names.items() if str(item["id"]) == str(query_plant_id)), "No plant selected")
selected_label = st.sidebar.selectbox("Active plant", options, index=options.index(default_label))
active_profile = profile_names.get(selected_label)
frame = latest_frame()
weather_context = st.session_state.get("weather_current", {})
readings = current_readings(frame, weather_context)

st.markdown("<div class='pg-eyebrow'>FIELD SYSTEMS &nbsp; / &nbsp; PLANT MONITORING</div>", unsafe_allow_html=True)
st.title("Your plant, understood.")
st.caption("A clear view of your plant’s environment, history and AI-assisted care.")
st.markdown(f"<div class='pg-time'>LOCAL TIME &nbsp;·&nbsp; {datetime.now(ZoneInfo('Asia/Kolkata')).strftime('%d %b %Y · %I:%M:%S %p IST')}</div>", unsafe_allow_html=True)

if page == "Overview":
    if mode == "DATA_COLLECTION":
        st.info("Data Collection Mode — readings are logged; watering controls are available in Watering Control after switching to Plant Care Mode.")
    elif mode == "PLANT_CARE":
        st.success("Plant Care Mode — dashboard pump controls are available in Watering Control.")
    else:
        st.warning("Arduino operating mode has not yet been confirmed. Start `python main.py` and refresh the dashboard.")
    show_reading_metrics(readings, active_profile)
    left, right = st.columns([1.7, 1])
    with left:
        st.subheader("Recent sensor activity")
        if frame.empty:
            st.info("🌱 **Waiting for your first real sensor reading**\n\nYour database is ready and currently contains zero sensor records. Connect the Arduino Nano, upload the collection sketch, then start `python main.py` in another terminal. No demo readings are being displayed.")
        else:
            chart_frame = frame.tail(300).melt(id_vars="timestamp", value_vars=["moisture", "light"], var_name="Sensor", value_name="Raw ADC")
            st.plotly_chart(px.line(chart_frame, x="timestamp", y="Raw ADC", color="Sensor", template=PLOT_TEMPLATE), use_container_width=True)
            st.caption("Values are raw ADC readings, not calibrated moisture percentages or lux.")
    with right:
        st.subheader("Active plant")
        if active_profile:
            st.markdown(f"### 🌱 {active_profile['name']}")
            st.write(active_profile.get("species") or "Species not recorded")
            score_data = environmental_score_breakdown(readings, active_profile)
            st.metric("Environmental suitability", "Not configured" if score_data["score"] is None else f"{score_data['score']}/100")
            st.caption("This is an environmental range score, not a medical diagnosis of plant health.")
            st.write(score_data["explanation"])
            if score_data["factors"]:
                st.dataframe(pd.DataFrame(score_data["factors"]), hide_index=True, use_container_width=True)
                outside = [item for item in score_data["factors"] if item["score"] < 100]
                if outside:
                    first_issue = outside[0]
                    action_text = {
                        "Soil moisture": "Check the soil manually and compare it with the plant's watering needs before watering.",
                        "Light": "Review the plant's placement and compare its light exposure with its species requirements."
                    }.get(first_issue["factor"], "Review this environmental factor against the plant's care requirements.")
                else:
                    action_text = "Available readings are within the configured ranges. Continue monitoring and record any care actions."
                st.info("**Next best action:** " + action_text)
        else:
            st.info("Create or select a plant profile to enable personalised comparisons.")
        st.subheader("System status")
        st.write("Database: Connected · Empty and ready" if frame.empty else "Database: Connected · Receiving/storing data")
        st.write(f"Sensor records stored: {len(frame):,}")
        st.write(f"Latest reading (IST): {format_ist_timestamp(frame.iloc[-1]['timestamp'].isoformat()) if not frame.empty else 'Not yet received'}")
    st.subheader("What's changed?")
    change_summary = reading_change_summary(frame, active_profile)
    if change_summary.get("records"):
        c1, c2 = st.columns(2)
        moisture_values = change_summary.get("moisture_percent", {})
        light_values = change_summary.get("light", {})
        if moisture_values.get("latest") is not None:
            c1.metric(f"Soil moisture change · {change_summary['records']} records",
                      f"{moisture_values['latest']:.1f}%", moisture_values.get("relative_change", "—"))
        else:
            c1.metric("Moisture sensor relative shift", light_safe(change_summary.get("moisture", {}).get("relative_change")), "ADC-based; calibrate for moisture %")
        c2.metric(f"Light reading relative shift · {change_summary['records']} records",
                  light_safe(light_values.get("relative_change")), "Relative change in raw LDR ADC")
        st.caption("Relative change compares the first and latest available readings in this history window. Soil moisture is shown as a true calibrated percentage only when wet/dry ADC limits are configured.")
        if st.button("Generate AI change summary", disabled=not bool(os.getenv("GEMINI_API_KEY"))):
            try:
                summary = summarize_plant_changes(
                    profile_context(active_profile) if active_profile else None,
                    change_summary,
                    db.get_care_events(active_profile["id"], limit=10) if active_profile else [],
                    detect_anomalies(frame.tail(1000).to_dict("records"))
                )
                st.markdown(summary)
                db.save_ai_assessment(active_profile["id"] if active_profile else None, "daily_summary", summary)
            except Exception as exc:
                st.error(str(exc))
    else:
        st.caption(change_summary["message"])

    st.subheader("Plant incident replay")
    if not frame.empty:
        replay = frame.tail(500).melt(id_vars="timestamp", value_vars=["moisture", "light"],
                                      var_name="Sensor", value_name="Raw ADC")
        st.plotly_chart(px.line(replay, x="timestamp", y="Raw ADC", color="Sensor",
                                template=PLOT_TEMPLATE, title="Recent sensor history"), use_container_width=True)
        st.caption("Interpret sensor changes alongside recorded watering and observations in the care timeline.")

    st.subheader("Anomaly watch")
    anomalies = detect_anomalies(frame.tail(1000).to_dict("records")) if not frame.empty else []
    if anomalies:
        for item in anomalies[-5:]:
            st.warning(item["message"])
    elif frame.empty:
        st.caption("Anomaly detection is waiting for real sensor readings. No assessment has been made yet.")
    else:
        st.caption("No rule-based anomalies found in the currently displayed readings. This does not guarantee sensor health.")

elif page == "Monitoring":
    st.subheader("Sensor monitoring")
    show_reading_metrics(readings, active_profile)
    if not frame.empty:
        st.plotly_chart(px.line(frame.tail(1000), x="timestamp", y=["moisture", "light"], template=PLOT_TEMPLATE), use_container_width=True)
        st.dataframe(frame.tail(50).sort_values("timestamp", ascending=False), use_container_width=True, hide_index=True)
        st.download_button("Download readings as CSV", frame.to_csv(index=False), "phytoguard_readings.csv", "text/csv")
    else:
        st.info("**No sensor history yet.** This is expected for a fresh setup. Start `python main.py` from the project root after connecting the Arduino. Charts and tables will populate automatically when real readings arrive.")
        st.markdown("**Collection checklist**")
        st.write("1. Upload the PHYTOGUARD data-collection sketch to the Nano.\n2. Connect the moisture sensor to A0.\n3. Start the logger in a terminal.\n4. Keep this dashboard open to monitor incoming records.")
    st.subheader("Outdoor weather context")
    st.caption("Weather API values describe outdoor conditions at the coordinates entered; they are not measurements inside the plant's pot or room.")
    c1, c2 = st.columns(2)
    lat = c1.number_input("Latitude", value=float(os.getenv("WEATHER_LATITUDE", "20.2961")), format="%.5f")
    lon = c2.number_input("Longitude", value=float(os.getenv("WEATHER_LONGITUDE", "85.8245")), format="%.5f")
    if st.button("Fetch temperature and humidity"):
        try:
            weather = get_weather(lat, lon)
            st.session_state["weather_current"] = weather
            st.success(f"Weather context updated: {weather['temperature_c']} °C · {weather['humidity_percent']}% RH")
            st.caption(f"Source: {weather['source']} · {weather['time']}. Refreshing the primary telemetry metrics…")
            st.rerun()
        except Exception as exc:
            st.error(f"Weather request failed: {exc}")

elif page == "Watering Control":
    st.subheader("Pump & watering control")
    st.caption("The dashboard queues commands in SQLite. Keep `python main.py` running: it is the only process that communicates with the Arduino serial port.")
    if st.button("Refresh hardware status"):
        st.rerun()

    hardware_state = db.get_hardware_state()
    status_cols = st.columns(6)
    status_cols[0].metric("Arduino", "ONLINE" if hardware_state.get("arduino_connected") else "OFFLINE")
    pump_connected = hardware_state.get("pump_connected")
    status_cols[1].metric("Pump connection", "YES" if pump_connected is True else "NO" if pump_connected is False else "UNKNOWN")
    status_cols[2].metric("Operating mode", hardware_state.get("mode") or "UNKNOWN")
    status_cols[3].metric("Pump status", hardware_state.get("pump_status") or "UNKNOWN")
    status_cols[4].metric("Auto watering", "ON" if hardware_state.get("auto_enabled") else "OFF")
    moisture_now = hardware_state.get("moisture_raw")
    status_cols[5].metric("Moisture ADC", "—" if moisture_now is None else str(moisture_now))

    if not hardware_state.get("arduino_connected"):
        st.error("Arduino bridge is offline. Start `python main.py` from the project root, then refresh.")
    elif pump_connected is False:
        st.warning("The Arduino reports `PUMP_CONNECTED = false`. Watering commands are disabled. Connect and verify the low-voltage pump/relay circuit before changing that one Arduino setting.")
    elif pump_connected is None:
        st.warning("Waiting for the Arduino firmware configuration message. Upload `arduino/phytoguard.ino` and restart `python main.py`.")
    else:
        st.success("Arduino confirms that the pump is configured as connected. Physical operation still requires a supervised low-voltage test.")

    st.markdown("#### Operating mode")
    mode_a, mode_b = st.columns(2)
    if mode_a.button("Switch to Plant Care Mode", disabled=not hardware_state.get("arduino_connected"), use_container_width=True):
        command_id = db.enqueue_hardware_command("MODE:CARE")
        st.info(f"Mode command #{command_id} queued. Refresh after the Arduino acknowledges it.")
    if mode_b.button("Return to Data Collection Mode", disabled=not hardware_state.get("arduino_connected"), use_container_width=True):
        command_id = db.enqueue_hardware_command("MODE:COLLECTION")
        st.info(f"Collection command #{command_id} queued. Automatic watering will be disabled by the Arduino.")

    care_mode = hardware_state.get("mode") == "PLANT_CARE"
    pump_ready = hardware_state.get("arduino_connected") and pump_connected is True and care_mode
    st.markdown("#### Manual watering")
    st.write("Use this for a supervised demonstration. It runs a short one-second pulse and does not depend on the moisture probe being present. Only press it when you have independently decided the plant needs water; removing the probe is not evidence that the soil is dry. The Arduino enforces a three-second absolute runtime limit and cooldown.")
    water_col, stop_col = st.columns(2)
    if water_col.button("WATER NOW · 1 SECOND", type="primary", disabled=not pump_ready, use_container_width=True):
        command_id = db.enqueue_hardware_command("PUMP:1000")
        st.success(f"Water command #{command_id} queued. Watch the Arduino pump status for confirmation.")
    if stop_col.button("STOP PUMP", disabled=not hardware_state.get("arduino_connected"), use_container_width=True):
        command_id = db.enqueue_hardware_command("STOP")
        st.warning(f"Stop command #{command_id} queued. STOP also disables automatic watering.")

    st.markdown("#### Automatic watering")
    st.warning("Automatic watering must only be enabled after calibrating this exact probe in the actual pot. For this sensor, higher raw ADC generally means drier soil. Removing the probe is not a valid watering trigger.")
    threshold_text = st.text_input("Calibrated dry-soil trigger (raw ADC)", placeholder="Enter your measured threshold, e.g. 320")
    calibration_confirmed = st.checkbox("I have calibrated this threshold using real soil readings, and the probe is fixed in the soil.")
    try:
        threshold_value = int(threshold_text.strip())
        threshold_valid = 1 <= threshold_value <= 989
    except (ValueError, AttributeError):
        threshold_value = None
        threshold_valid = False
    auto_col, auto_off_col = st.columns(2)
    if auto_col.button("ENABLE AUTO WATERING", disabled=not (pump_ready and calibration_confirmed and threshold_valid) or hardware_state.get("auto_enabled", False), use_container_width=True):
        command_id = db.enqueue_hardware_command(f"AUTO:ON:{threshold_value}")
        st.info(f"Auto-watering command #{command_id} queued. Wait for Arduino acknowledgement and refresh status.")
    if auto_off_col.button("DISABLE AUTO WATERING", disabled=not (hardware_state.get("arduino_connected") and hardware_state.get("auto_enabled")), use_container_width=True):
        command_id = db.enqueue_hardware_command("AUTO:OFF")
        st.info(f"Auto-off command #{command_id} queued.")

    st.caption("Firmware safeguards: Plant Care Mode required; pump must be confirmed connected; each pulse is at most 1 second for automatic watering; absolute pump runtime is capped at 3 seconds; 60-second cooldown; automatic watering rearms only after the reading drops below the threshold with hysteresis. A near-air reading guard catches the previously observed ~1000 ADC probe-out reading, but analogue readings cannot guarantee detection of every disconnected-probe fault. Keep the probe inserted during automatic operation.")
    recent_commands = db.get_recent_hardware_commands(limit=8)
    st.markdown("#### Recent command queue")
    if recent_commands:
        command_frame = pd.DataFrame(recent_commands)
        st.dataframe(command_frame[["id", "command", "status", "result", "created_at"]], use_container_width=True, hide_index=True)
    else:
        st.caption("No watering or mode commands have been queued.")

elif page == "Plant Profiles":
    st.subheader("Plant profile management")
    st.write("Create profiles for individual plants. AI can suggest species-care ranges from a photograph; calibrate your own ADC sensor endpoints separately.")
    st.markdown("#### Identify plant and suggest care parameters")
    profile_photo = st.file_uploader("Upload a plant photograph", type=["jpg", "jpeg", "png", "webp"], key="profile_photo_upload", help="Use a clear photograph showing leaves and, if possible, the whole plant.")
    if profile_photo:
        st.image(profile_photo, caption="Photo for plant identification", width=220)
    if st.button("Detect Parameters with AI", type="primary", disabled=profile_photo is None):
        with st.spinner("Identifying the plant and researching suitable care ranges…"):
            detected = detect_plant_profile_parameters(profile_photo.getvalue(), profile_photo.type or "image/jpeg")
        if detected.get("error"):
            st.error(f"AI parameter detection failed: {detected['error']}")
        else:
            st.session_state["profile_detection"] = detected
            st.session_state["profile_species"] = detected.get("species") or ""
            st.session_state["profile_notes"] = detected.get("care_notes") or ""
            for field in ("moisture_min", "moisture_max", "light_min", "light_max", "temperature_min", "temperature_max", "humidity_min", "humidity_max"):
                value = detected.get(field)
                st.session_state[f"profile_{field}"] = 0.0 if value is None else float(value)
            st.success("AI suggestions detected. Review and edit them below before saving.")
    detected = st.session_state.get("profile_detection")
    if detected and not detected.get("error"):
        st.info("AI suggestions are estimates, not verified measurements. Moisture ADC and LDR ADC calibration cannot be inferred from an image and have intentionally been left unset.")
    st.divider()
    with st.form("new_profile"):
        name = st.text_input("Plant name", placeholder="e.g. Living-room Money Plant", key="profile_name")
        species = st.text_input("Species", placeholder="Epipremnum aureum", key="profile_species")
        location = st.text_input("Location", placeholder="e.g. Near east-facing window", key="profile_location")
        st.markdown("**Optional target ranges**")
        a, b = st.columns(2)
        moisture_min = a.number_input("Moisture ADC minimum · wet reference", 0.0, 1023.0, 0.0, key="profile_moisture_min")
        moisture_max = b.number_input("Moisture ADC maximum · dry reference", 0.0, 1023.0, 0.0, key="profile_moisture_max")
        c, d = st.columns(2)
        light_min = c.number_input("Light ADC minimum", 0.0, 1023.0, 0.0, key="profile_light_min")
        light_max = d.number_input("Light ADC maximum", 0.0, 1023.0, 0.0, key="profile_light_max")
        e, f = st.columns(2)
        temp_min = e.number_input("Temperature minimum °C", -10.0, 60.0, 0.0, key="profile_temperature_min")
        temp_max = f.number_input("Temperature maximum °C", -10.0, 60.0, 0.0, key="profile_temperature_max")
        g, h = st.columns(2)
        humidity_min = g.number_input("Humidity minimum %", 0.0, 100.0, 0.0, key="profile_humidity_min")
        humidity_max = h.number_input("Humidity maximum %", 0.0, 100.0, 0.0, key="profile_humidity_max")
        notes = st.text_area("Care notes", key="profile_notes")
        submitted = st.form_submit_button("Create plant profile")
        if submitted:
            if not name.strip():
                st.error("Enter a plant name.")
            elif (moisture_max and moisture_max < moisture_min) or (light_max and light_max < light_min) or (temp_max and temp_max < temp_min) or (humidity_max and humidity_max < humidity_min):
                st.error("Each maximum must be greater than or equal to its minimum.")
            else:
                create_profile(name, species, location=location,
                    moisture_min=moisture_min if moisture_max else None, moisture_max=moisture_max or None,
                    light_min=light_min if light_max else None, light_max=light_max or None,
                    temperature_min=temp_min if temp_max else None, temperature_max=temp_max or None,
                    humidity_min=humidity_min if humidity_max else None, humidity_max=humidity_max or None, notes=notes)
                st.success("Plant profile created. Select it from the sidebar.")
                st.session_state.pop("profile_detection", None)
                st.rerun()
    if profiles:
        st.subheader("Saved profiles")
        st.dataframe(pd.DataFrame(profiles).drop(columns=["created_at", "updated_at"], errors="ignore"), use_container_width=True, hide_index=True)
        st.markdown("**Edit an existing profile**")
        edit_labels = {f"{item['name']} (ID {item['id']})": item for item in profiles}
        chosen_edit = st.selectbox("Choose profile", list(edit_labels), key="edit_profile_choice")
        selected_edit = edit_labels[chosen_edit]
        with st.form("edit_profile_form"):
            edit_name = st.text_input("Plant name", value=selected_edit["name"])
            edit_species = st.text_input("Species", value=selected_edit.get("species") or "")
            edit_location = st.text_input("Location", value=selected_edit.get("location") or "")
            edit_notes = st.text_area("Care notes", value=selected_edit.get("notes") or "")
            if st.form_submit_button("Save profile details"):
                from backend.plant_manager import edit_profile
                edit_profile(selected_edit["id"], edit_name, edit_species, location=edit_location, notes=edit_notes,
                    moisture_min=selected_edit.get("moisture_min"), moisture_max=selected_edit.get("moisture_max"),
                    light_min=selected_edit.get("light_min"), light_max=selected_edit.get("light_max"),
                    temperature_min=selected_edit.get("temperature_min"), temperature_max=selected_edit.get("temperature_max"),
                    humidity_min=selected_edit.get("humidity_min"), humidity_max=selected_edit.get("humidity_max"))
                st.success("Plant profile updated.")
                st.rerun()

elif page == "PHYTOCARE":
    st.markdown("## 🌿 PHYTOCARE")
    st.caption("AI Plant Health Intelligence · Observe symptoms, investigate possible causes and track recovery.")
    if not active_profile:
        st.warning("Select or create a plant profile from the sidebar before starting a PHYTOCARE assessment.")
    doctor_tabs = st.tabs(["SOS Scan", "Recovery Comparison", "Rescue Plan", "Case History"])
    with doctor_tabs[0]:
        st.markdown("### Plant health scan")
        st.write("Upload a clear photo of affected leaves or the whole plant. PHYTOCARE combines visible evidence with the selected plant profile and latest sensor readings.")
        image = st.file_uploader("Upload plant photograph", type=["jpg", "jpeg", "png", "webp"], key="phytocare_scan")
        if image:
            st.image(image, use_container_width=True)
        if image and active_profile and st.button("Run PHYTOCARE assessment", type="primary"):
            try:
                with st.spinner("Analysing visible symptoms and available plant context..."):
                    result = analyze_plant_image(image.getvalue(), image.type, task="health",
                        plant_profile=profile_context(active_profile), sensor_readings=readings)
                st.markdown("#### Assessment report")
                st.markdown(result)
                db.save_ai_assessment(active_profile["id"], "phytocare_scan", result)
                db.log_care_event(active_profile["id"], "PHYTOCARE assessment", "A visual plant-health assessment was saved.")
                st.success("Assessment saved to this plant's case history.")
            except Exception as exc:
                st.error(str(exc))
        st.caption("AI findings are possible explanations, not confirmed diagnoses. Photo quality and lighting affect results.")
    with doctor_tabs[1]:
        st.markdown("### Recovery comparison")
        st.write("Compare two photographs of the same plant. Similar angle, distance and lighting make comparisons more useful.")
        before = st.file_uploader("Before photograph", type=["jpg", "jpeg", "png", "webp"], key="phytocare_before")
        after = st.file_uploader("After photograph", type=["jpg", "jpeg", "png", "webp"], key="phytocare_after")
        if before and after:
            c1, c2 = st.columns(2)
            c1.image(before, caption="Before", use_container_width=True)
            c2.image(after, caption="After", use_container_width=True)
        if before and after and active_profile and st.button("Compare plant recovery"):
            try:
                with st.spinner("Comparing visible changes..."):
                    result = compare_plant_photos(before.getvalue(), before.type, after.getvalue(),
                                                  after.type, profile_context(active_profile))
                st.markdown(result)
                db.save_ai_assessment(active_profile["id"], "recovery_comparison", result)
                st.success("Comparison saved to case history.")
            except Exception as exc:
                st.error(str(exc))
    with doctor_tabs[2]:
        st.markdown("### Plant Rescue Plan")
        st.write("Generate a prioritised care plan using the latest available evidence.")
        previous_cases = db.get_ai_assessments(active_profile["id"], limit=10) if active_profile else []
        prior_assessment = next((x["result"] for x in previous_cases
                                 if x["assessment_type"] in ("phytocare_scan", "recovery_comparison")), None)
        if active_profile and st.button("Generate rescue plan", type="primary"):
            try:
                with st.spinner("Preparing a plant-specific action plan..."):
                    result = create_rescue_plan(profile_context(active_profile), readings,
                        prior_assessment, db.get_care_events(active_profile["id"], limit=10))
                st.markdown(result)
                db.save_ai_assessment(active_profile["id"], "rescue_plan", result)
                db.log_care_event(active_profile["id"], "Rescue plan generated", "PHYTOCARE generated a care plan.")
            except Exception as exc:
                st.error(str(exc))
        if not active_profile:
            st.info("Select a plant profile to generate a personalised plan.")
    with doctor_tabs[3]:
        st.markdown("### Diagnostic case history")
        if active_profile:
            cases = db.get_ai_assessments(active_profile["id"], limit=30)
            cases = [x for x in cases if x["assessment_type"] in
                     ("phytocare_scan", "recovery_comparison", "rescue_plan")]
            if cases:
                for case in cases:
                    with st.expander(f"{case['assessment_type'].replace('_', ' ').title()} · {format_ist_timestamp(case['timestamp'])}"):
                        st.markdown(case["result"])
            else:
                st.info("No PHYTOCARE cases have been saved for this plant yet.")
        else:
            st.info("Select a plant profile to view its diagnostic history.")

elif page == "AI Hub":
    st.subheader("AI plant intelligence")
    if not os.getenv("GEMINI_API_KEY"):
        st.warning("Gemini is not configured yet. Add GEMINI_API_KEY to your local .env file. Never paste the key into the dashboard or commit it to Git.")
    tabs = st.tabs(["Plant Identification", "Plant Assistant", "Care Timeline"])
    with tabs[0]:
        st.write("Upload a clear photo of the whole plant or its leaves to identify the likely species.")
        image = st.file_uploader("Plant identification photo", type=["jpg", "jpeg", "png", "webp"], key="identify_image")
        if image and st.button("Identify plant"):
            try:
                result = analyze_plant_image(image.getvalue(), image.type, task="identify")
                st.write(result)
                db.save_ai_assessment(active_profile["id"] if active_profile else None, "identification", result)
                st.caption("Review the identification before using it to set care ranges.")
            except Exception as exc:
                st.error(str(exc))
    with tabs[1]:
        question = st.text_area("Ask about plant care", placeholder="Why might the leaves be turning yellow?", key="plant_assistant_question")
        if st.button("Ask assistant", type="primary", key="ask_plant_assistant"):
            if not question.strip():
                st.warning("Enter a question first.")
            else:
                try:
                    with st.spinner("PHYTOCARE is analysing your question and plant context..."):
                        answer = ask_plant_assistant(
                            question.strip(),
                            profile_context(active_profile) if active_profile else None,
                            readings,
                            st.session_state.get("weather_current"),
                        )
                    if answer and answer.strip():
                        st.session_state["plant_assistant_last_answer"] = answer
                        db.save_ai_assessment(active_profile["id"] if active_profile else None, "assistant", answer)
                    else:
                        st.session_state["plant_assistant_last_answer"] = "The AI returned no displayable text. Check the Gemini configuration and try again."
                except Exception as exc:
                    st.error(f"Plant Assistant error: {exc}")
        if st.session_state.get("plant_assistant_last_answer"):
            st.markdown("#### PHYTOCARE response")
            st.markdown(st.session_state["plant_assistant_last_answer"])
    with tabs[2]:
        st.write("Record care actions to build a timeline for the selected plant.")
        if active_profile:
            with st.form("care_event"):
                event_type = st.selectbox("Event", ["Watered", "Fertilised", "Repotted", "Pruned", "Observation", "Other"])
                notes = st.text_input("Notes")
                if st.form_submit_button("Save event"):
                    db.log_care_event(active_profile["id"], event_type, notes)
                    st.success("Care event saved.")
            events = db.get_care_events(active_profile["id"])
            if events:
                event_frame = pd.DataFrame(events)
                if "timestamp" in event_frame.columns:
                    event_frame["timestamp"] = event_frame["timestamp"].apply(format_ist_timestamp)
                st.dataframe(event_frame, use_container_width=True, hide_index=True)
        else:
            st.info("Select a plant profile from the sidebar to record and view its care timeline.")

elif page == "Plant Passport":
    st.subheader("Plant Passport")
    if active_profile:
        score_data = environmental_score_breakdown(readings, active_profile)
        render_plant_passport(active_profile, readings, score_data)
    else:
        st.info("Select a plant profile from the sidebar to view its digital passport.")

else:
    st.subheader("Settings")
    st.write("Configuration is stored locally. Keep API keys in `.env`; do not share or commit that file.")
    st.code("GEMINI_API_KEY=your_key_here\nGEMINI_MODEL=gemini-3.8-flash\nGEMINI_FALLBACK_MODEL=gemini-3.5-flash-lite\nWEATHER_LATITUDE=20.2961\nWEATHER_LONGITUDE=85.8245", language="bash")
    st.caption("Weather coordinates are editable in Monitoring. Weather API reports outdoor conditions only.")
    st.write(f"Database path: `{db.DB_PATH}`")

st.divider()
st.caption("PHYTOGUARD · Local sensor data · AI outputs are advisory · Pump controls require Arduino confirmation")
