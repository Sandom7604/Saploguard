import pytest
from backend import database
from backend.plant_manager import create_profile, list_profiles, environmental_score


def test_create_and_list_profile(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "plants.db")
    database.initialize_database()
    create_profile("Desk plant", "Epipremnum aureum", moisture_min=300, moisture_max=700)
    profiles = list_profiles()
    assert len(profiles) == 1
    assert profiles[0]["name"] == "Desk plant"
    assert profiles[0]["species"] == "Epipremnum aureum"


def test_profile_requires_name():
    with pytest.raises(ValueError):
        create_profile("   ")


def test_environmental_score_uses_only_configured_ranges():
    assert environmental_score({"moisture": 500, "light": 200}, {"moisture_min": 300, "moisture_max": 700}) == 100
    assert environmental_score({"moisture": 500}, {}) is None
