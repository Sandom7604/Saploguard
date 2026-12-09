from backend.plant_manager import environmental_score, environmental_score_breakdown


def test_environmental_score_explains_in_range_readings():
    profile = {"moisture_min": 300, "moisture_max": 700, "light_min": 200, "light_max": 800}
    result = environmental_score_breakdown({"moisture": 500, "light": 400}, profile)
    assert result["score"] == 100
    assert len(result["factors"]) == 2
    assert "within" in result["explanation"].lower()


def test_environmental_score_flags_out_of_range_factor():
    profile = {"moisture_min": 300, "moisture_max": 700, "light_min": 200, "light_max": 800}
    result = environmental_score_breakdown({"moisture": 900, "light": 400}, profile)
    assert result["score"] < 100
    moisture = next(item for item in result["factors"] if item["factor"] == "Soil moisture")
    assert moisture["status"] == "Above configured range"
    assert "soil moisture" in result["explanation"].lower()


def test_environmental_score_is_unavailable_without_configured_ranges():
    result = environmental_score_breakdown({"moisture": 500, "light": 400}, {})
    assert result["score"] is None
    assert result["factors"] == []
    assert environmental_score({"moisture": 500}, {}) is None
