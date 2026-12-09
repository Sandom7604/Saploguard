import requests

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


def get_weather(latitude, longitude, timeout=8):
    """Fetch outdoor temperature and relative humidity; requires internet."""
    response = requests.get(
        OPEN_METEO_URL,
        params={
            "latitude": latitude,
            "longitude": longitude,
            "current": "temperature_2m,relative_humidity_2m",
            "timezone": "auto",
        },
        timeout=timeout,
    )
    response.raise_for_status()
    current = response.json().get("current", {})
    return {
        "temperature_c": current.get("temperature_2m"),
        "humidity_percent": current.get("relative_humidity_2m"),
        "time": current.get("time"),
        "source": "Open-Meteo",
    }
