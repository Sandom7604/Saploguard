from backend.sensor_processor import moisture_data, light_data


def test_moisture_returns_raw_adc_value():
    assert moisture_data({"moisture": 640}) == {"moisture_raw": 640}


def test_moisture_rejects_out_of_range_values():
    assert moisture_data({"moisture": 1024}) is None
    assert moisture_data({"moisture": "640"}) is None


def test_light_returns_raw_adc_value():
    assert light_data({"light": 820}) == {"light_raw": 820}


def test_light_rejects_invalid_values():
    assert light_data({"light": -1}) is None
    assert light_data({}) is None
