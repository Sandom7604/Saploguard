from backend.anomaly import detect_anomalies


def test_detects_missing_sensor_value():
    rows = [{"timestamp": f"2026-11-05T10:{i:02d}:00Z", "moisture": None if i == 2 else 500, "light": 200} for i in range(4)]
    results = detect_anomalies(rows)
    assert any(item["kind"] == "missing" and item["sensor"] == "moisture" for item in results)


def test_empty_input_returns_no_findings():
    assert detect_anomalies([]) == []
