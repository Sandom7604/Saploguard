import pytest

from main import validate_sensor_message


def test_accepts_valid_sensor_message():
    message = {
        "type": "sensor",
        "moisture": 512,
        "light": 900,
        "ir": 1,
    }
    assert validate_sensor_message(message) == (512, 900, 1)


@pytest.mark.parametrize("message", [
    None,
    [],
    "sensor",
    {},
    {"type": "pump", "status": "ON"},
    {"type": "mode", "mode": "DATA_COLLECTION"},
])
def test_rejects_non_sensor_messages(message):
    assert validate_sensor_message(message) is None


@pytest.mark.parametrize("field,value", [
    ("moisture", -1),
    ("moisture", 1024),
    ("moisture", 12.5),
    ("moisture", True),
    ("light", -1),
    ("light", 1024),
    ("light", "500"),
    ("light", False),
    ("ir", -1),
    ("ir", 2),
    ("ir", 0.0),
    ("ir", True),
])
def test_rejects_invalid_sensor_values(field, value):
    message = {"type": "sensor", "moisture": 500, "light": 400, "ir": 1}
    message[field] = value
    assert validate_sensor_message(message) is None


def test_accepts_temporary_moisture_only_sketch():
    assert validate_sensor_message({"moisture": 500, "light": None, "ir": None}) == (500, None, None)


def test_accepts_missing_light_and_ir():
    assert validate_sensor_message({"type": "sensor", "moisture": 500, "light": None, "ir": None}) == (500, None, None)
