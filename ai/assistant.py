"""Gemini-powered plant assistance with resilient retries and safe fallbacks."""
import json
import os
import re
import time
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
ENV_CONFIG = dotenv_values(ROOT / ".env")

DEFAULT_MODEL = "gemini-3.5-flash-lite"
FALLBACK_MODEL = "gemini-3.8-flash"


def _client():
    api_key = str(ENV_CONFIG.get("GEMINI_API_KEY") or "").strip()
    if not api_key:
        raise RuntimeError("GEMINI_API_KEY is not configured. Add it to your .env file.")
    try:
        from google import genai
    except ImportError as exc:
        raise RuntimeError("Install the Gemini SDK with: pip install google-genai") from exc
    return genai.Client(api_key=api_key)


def _extract_candidate_text(response):
    candidates = getattr(response, "candidates", None) or []
    if not candidates:
        feedback = getattr(response, "prompt_feedback", None)
        reason = getattr(feedback, "block_reason", None) if feedback else None
        if reason:
            raise RuntimeError(f"Gemini blocked the prompt (reason: {reason}). Try rephrasing it.")
        raise RuntimeError("Gemini returned no response candidates. Check the prompt and API response details.")

    candidate = candidates[0]
    content = getattr(candidate, "content", None)
    parts = getattr(content, "parts", None) or []
    text_parts = []
    for part in parts:
        if getattr(part, "thought", False):
            continue
        value = getattr(part, "text", None)
        if isinstance(value, str) and value.strip():
            text_parts.append(value.strip())

    result = "\n".join(text_parts).strip()
    if result:
        return result

    finish_reason = getattr(candidate, "finish_reason", None)
    safety_ratings = getattr(candidate, "safety_ratings", None)
    if finish_reason:
        detail = f" (finish reason: {finish_reason})"
        if safety_ratings:
            detail += ". Safety feedback is available in the response metadata."
        raise RuntimeError("Gemini returned no displayable text" + detail + ".")
    raise RuntimeError("Gemini returned an empty response with no displayable text parts.")


def _generate(contents, *, json_mode=False):
    """Call Gemini with bounded retries, model fallback and explicit response checks."""
    client = _client()
    primary = str(ENV_CONFIG.get("GEMINI_MODEL") or DEFAULT_MODEL).strip() or DEFAULT_MODEL
    fallback = str(ENV_CONFIG.get("GEMINI_FALLBACK_MODEL") or FALLBACK_MODEL).strip() or FALLBACK_MODEL
    models = [primary]
    if fallback != primary:
        models.append(fallback)
    last_error = None

    for model in models:
        for attempt in range(4):  # initial attempt + at most three retries
            try:
                from google.genai import types
                config_kwargs = {"candidate_count": 1, "max_output_tokens": 1400}
                if json_mode:
                    config_kwargs["response_mime_type"] = "application/json"
                config = types.GenerateContentConfig(**config_kwargs)
                response = client.models.generate_content(
                    model=model, contents=contents, config=config
                )
                return _extract_candidate_text(response)
            except Exception as exc:  # SDK exception classes vary across versions
                last_error = exc
                message = str(exc).lower()
                retryable = any(token in message for token in (
                    "429", "resource_exhausted", "rate limit", "503", "unavailable",
                    "overloaded", "500", "internal", "timeout", "temporarily",
                ))
                if retryable and attempt < 3:
                    time.sleep(0.8 * (2 ** attempt))
                    continue
                # A model-specific/access error should move to the configured fallback.
                break

    raise RuntimeError(
        f"Gemini request failed using {', '.join(models)}. Last error: {last_error}"
    )


def _parse_json(text):
    cleaned = re.sub(r"^\s*```(?:json)?\s*|\s*```\s*$", "", text or "", flags=re.IGNORECASE)
    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if not match:
        raise ValueError("Gemini did not return a JSON object.")
    return json.loads(match.group(0))


def _profile_fallback(error=""):
    return {
        "species": "", "moisture_min": None, "moisture_max": None,
        "temperature_min": None, "temperature_max": None,
        "humidity_min": None, "humidity_max": None,
        "light_min": None, "light_max": None,
        "care_notes": "AI detection was unavailable. Enter care ranges from a reliable horticultural source and calibrate your own sensors.",
        "error": str(error) if error else "",
    }


def detect_plant_profile_parameters(image_bytes, mime_type):
    """Suggest species care ranges from a photo"""
    result = _profile_fallback()
    text = ""
    try:
        from google.genai import types
        image_part = types.Part.from_bytes(data=image_bytes, mime_type=mime_type)
        prompt = """Inspect this plant photograph and return ONLY valid JSON with these keys: species, moisture_min, moisture_max, temperature_min, temperature_max, humidity_min, humidity_max, light_min, light_max, care_notes. Identify the likely common and botanical name cautiously. Suggest reasonable horticultural target ranges for temperature in Celsius and relative humidity in percent. IMPORTANT: moisture_min/moisture_max are this user's sensor ADC calibration endpoints and cannot be inferred from a photograph; return null for both. light_min/light_max in this project are raw LDR ADC calibration endpoints and cannot be inferred from a photograph; return null for both. Do not fabricate those four values. If species identification is uncertain, say so in care_notes and use conservative general ranges or null. Numeric values only for numeric fields."""
        text = _generate([prompt, image_part], json_mode=True)
        parsed = _parse_json(text)
        keys = ("species", "moisture_min", "moisture_max", "temperature_min", "temperature_max", "humidity_min", "humidity_max", "light_min", "light_max", "care_notes")
        result = {key: parsed.get(key) for key in keys}
        for key in ("moisture_min", "moisture_max", "temperature_min", "temperature_max", "humidity_min", "humidity_max", "light_min", "light_max"):
            value = result.get(key)
            if value is not None:
                result[key] = float(value)
        result["species"] = str(result.get("species") or "")
        result["care_notes"] = str(result.get("care_notes") or "")
        result["error"] = ""
        return result
    except Exception as exc:
        fallback = _profile_fallback(exc)
        return fallback


def ask_plant_assistant(question, plant_profile=None, sensor_readings=None, weather=None, history=None):
    context = {"plant_profile": plant_profile or {}, "sensor_readings": sensor_readings or {},
               "outdoor_weather_context": weather or {}, "recent_care_history": history or []}
    prompt = ("You are a cautious plant-care assistant. Give practical, non-chemical first steps. "
              "Do not claim certainty from incomplete data. Distinguish outdoor weather from conditions at the plant. "
              "Raw ADC readings are not percentages or lux unless calibrated. "
              f"Context: {context}\nUser question: {question}")
    result = ""
    try:
        result = _generate(prompt)
        return result
    except Exception as exc:
        return f"The AI assistant is temporarily unavailable ({exc}). Please use the measured readings and plant-care notes for now."


def analyze_plant_image(image_bytes, mime_type, task="health", plant_profile=None, sensor_readings=None):
    from google.genai import types
    result = ""
    try:
        if task == "identify":
            instruction = "Identify the plant if possible. Return likely common name, scientific name, confidence, visible evidence, and what additional photo would help. Do not overstate certainty."
        else:
            instruction = ("Assess only visible plant symptoms. Describe observations, possible causes (not a definitive diagnosis), "
                           "confidence and safe first steps. Do not prescribe pesticides, fungicides or chemical dosages. "
                           "Mention image-only diagnosis limitations.")
        prompt = f"{instruction}\nPlant profile: {plant_profile or {}}\nSensor readings: {sensor_readings or {}}"
        result = _generate([prompt, types.Part.from_bytes(data=image_bytes, mime_type=mime_type)])
        return result
    except Exception as exc:
        return f"The image assessment could not be completed: {exc}"


def assess_crop_image(image_bytes, mime_type, plant_profile=None, sensor_readings=None,
                      weather=None, care_history=None):
    """Return a cautious, structured crop assessment for a saved camera snapshot."""
    fallback = {
        "condition": "Assessment unavailable",
        "severity": "none",
        "likely_causes": [],
        "visible_evidence": [],
        "confidence_note": "The image model could not assess this photo. No buzzer alert was triggered.",
        "recommended_next_steps": ["Review the saved photo and try again when the AI service is available."],
        "assessment_status": "unavailable",
    }
    try:
        from google.genai import types
        prompt = (
            "Review this crop photograph alongside the supplied plant, sensor, weather, and care context. "
            "Return only a JSON object with keys condition (short text), severity (exactly none, minor, or major), "
            "likely_causes (array of possibilities, never diagnoses), visible_evidence (array), confidence_note "
            "(include image-only limitations), and recommended_next_steps (array of safe steps). "
            "Use none when no issue is visible or the image is unclear. Use minor for limited leaf damage, mild "
            "wilting, or early stress. Use major only when severe visible crop damage affects about half or more "
            "of the crop, clear flame/smoke is visible, or another obvious urgent hazard is present. Never infer "
            "fire from plant discoloration. Do not recommend chemicals or claim certainty. "
            f"Plant profile: {plant_profile or {}}\nSensor snapshot: {sensor_readings or {}}\n"
            f"Outdoor weather context: {weather or {}}\nRecent care events: {care_history or []}"
        )
        text = _generate([prompt, types.Part.from_bytes(data=image_bytes, mime_type=mime_type)], json_mode=True)
        assessment = _parse_json(text)
        severity = str(assessment.get("severity", "none")).lower().strip()
        if severity not in {"none", "minor", "major"}:
            severity = "none"
        def list_of_strings(key, limit, length):
            values = assessment.get(key)
            if not isinstance(values, list):
                return []
            return [str(item)[:length] for item in values[:limit]]
        return {
            "condition": str(assessment.get("condition") or "No clear issue identified")[:500],
            "severity": severity,
            "likely_causes": list_of_strings("likely_causes", 6, 240),
            "visible_evidence": list_of_strings("visible_evidence", 6, 240),
            "confidence_note": str(assessment.get("confidence_note") or "Image-only assessment; review before acting.")[:500],
            "recommended_next_steps": list_of_strings("recommended_next_steps", 6, 300),
            "assessment_status": "complete",
        }
    except Exception as exc:
        fallback["confidence_note"] = f"Assessment could not be completed ({exc}). No buzzer alert was triggered."
        return fallback


def compare_plant_photos(before_bytes, before_mime, after_bytes, after_mime, plant_profile=None):
    from google.genai import types
    result = ""
    try:
        prompt = ("Compare these two photographs of the same plant, BEFORE then AFTER. Describe visible differences only; "
                  "say whether condition appears improved, worsened or unchanged and explain evidence. Do not infer a confirmed "
                  "disease or claim a treatment caused change. Mention lighting/angle limitations and give safe next steps. "
                  f"Plant profile: {plant_profile or {}}")
        parts = [prompt, "BEFORE PHOTO:", types.Part.from_bytes(data=before_bytes, mime_type=before_mime),
                 "AFTER PHOTO:", types.Part.from_bytes(data=after_bytes, mime_type=after_mime)]
        result = _generate(parts)
        return result
    except Exception as exc:
        return f"The photo comparison could not be completed: {exc}"


def create_rescue_plan(plant_profile=None, sensor_readings=None, assessment=None, care_history=None):
    prompt = ("Create a short, prioritised plant-care action plan. Separate observed evidence from possibilities. "
              "Use safe, non-chemical first steps. Do not prescribe pesticides, fungicides, fertiliser dosages or guaranteed cures. "
              "Do not recommend watering solely from raw ADC unless calibrated thresholds support it. "
              f"Plant profile: {plant_profile or {}}\nLatest readings: {sensor_readings or {}}\n"
              f"Previous visual assessment: {assessment or 'None'}\nCare history: {care_history or []}")
    result = ""
    try:
        result = _generate(prompt)
        return result
    except Exception as exc:
        return f"A rescue plan could not be generated: {exc}"


def summarize_plant_changes(plant_profile=None, readings_summary=None, care_history=None, anomalies=None):
    prompt = ("Write a concise daily plant-care update using only supplied evidence. Separate measured changes, logged care events, "
              "possible interpretations and suggested next action. If data is sparse, say so. Raw ADC is not a percentage or lux. "
              f"Plant profile: {plant_profile or {}}\nReading summary: {readings_summary or {}}\n"
              f"Care history: {care_history or []}\nSensor alerts: {anomalies or []}")
    result = ""
    try:
        result = _generate(prompt)
        return result
    except Exception as exc:
        return f"An AI change summary could not be generated: {exc}"
