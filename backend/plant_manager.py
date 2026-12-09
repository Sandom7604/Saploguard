from .database import get_plant_profiles, get_plant_profile, save_plant_profile, update_plant_profile


def create_profile(name, species="", **details):
    name = (name or "").strip()
    if not name:
        raise ValueError("A plant name is required.")
    profile = {"name": name, "species": (species or "").strip(), **details}
    save_plant_profile(profile)


def edit_profile(plant_id, name, species="", **details):
    if not (name or "").strip():
        raise ValueError("A plant name is required.")
    update_plant_profile(plant_id, {"name": name.strip(), "species": (species or "").strip(), **details})


def list_profiles():
    return get_plant_profiles()


def get_profile(plant_id):
    return get_plant_profile(plant_id)


def environmental_score_breakdown(readings, profile):
    """Explainable environmental suitability using configured, available sensor ranges."""
    checks = []
    ranges = (
        ("moisture", "moisture_min", "moisture_max", "Soil moisture", "raw ADC"),
        ("light", "light_min", "light_max", "Light", "raw ADC"),
        ("temperature", "temperature_min", "temperature_max", "Temperature", "°C"),
        ("humidity", "humidity_min", "humidity_max", "Humidity", "% RH"),
    )
    for reading_key, low_key, high_key, label, unit in ranges:
        value = readings.get(reading_key)
        low, high = profile.get(low_key), profile.get(high_key)
        if value is None or low is None or high is None:
            continue
        if low <= value <= high:
            score, status = 100.0, "Within configured range"
        else:
            distance = low - value if value < low else value - high
            span = max(float(high) - float(low), 1.0)
            score = max(0.0, 100.0 - 100.0 * float(distance) / span)
            status = "Below configured range" if value < low else "Above configured range"
        checks.append({
            "factor": label, "value": value, "unit": unit,
            "minimum": low, "maximum": high,
            "score": round(score), "status": status,
        })
    if not checks:
        return {"score": None, "factors": [], "explanation": "Configure target ranges and collect sensor readings to calculate a score."}
    score = round(sum(item["score"] for item in checks) / len(checks))
    outside = [item for item in checks if item["score"] < 100]
    if outside:
        explanation = "The score is reduced because " + " and ".join(
            f"{item['factor'].lower()} is {item['status'].lower()}" for item in outside
        ) + "."
    else:
        explanation = "All available readings are within the configured target ranges."
    return {"score": score, "factors": checks, "explanation": explanation}


def environmental_score(readings, profile):
    """Return a transparent suitability score from available configured ranges."""
    return environmental_score_breakdown(readings, profile)["score"]
