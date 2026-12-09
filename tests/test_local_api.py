from fastapi.testclient import TestClient

from backend import database as db
from backend.api import app


def test_local_api_health_is_public_and_non_sensitive():
    with TestClient(app) as client:
        response = client.get('/api/health')
    assert response.status_code == 200
    assert response.json()['ok'] is True
    assert 'token' not in response.text.lower()


def test_local_api_requires_bearer_token(monkeypatch, tmp_path):
    monkeypatch.setattr(db, 'DB_PATH', tmp_path / 'api-test.db')
    monkeypatch.setenv('PHYTOGUARD_API_TOKEN', 'test-secret-token')
    with TestClient(app) as client:
        public_response = client.get('/api/status')
        protected_response = client.post('/api/profiles', json={'name': 'No token'})
        response = client.get('/api/status', headers={'Authorization': 'Bearer test-secret-token'})
    assert public_response.status_code == 200
    assert protected_response.status_code == 401
    assert response.status_code == 200
    assert response.json()['database'] == 'connected'


def test_local_api_creates_profile_with_auth(monkeypatch, tmp_path):
    monkeypatch.setattr(db, 'DB_PATH', tmp_path / 'profile-test.db')
    monkeypatch.setenv('PHYTOGUARD_API_TOKEN', 'test-secret-token')
    payload = {'name': 'Test Money Plant', 'species': 'Epipremnum aureum', 'moisture_min': 170, 'moisture_max': 320}
    with TestClient(app) as client:
        response = client.post('/api/profiles', json=payload, headers={'Authorization': 'Bearer test-secret-token'})
    assert response.status_code == 200
    assert response.json()['item']['name'] == 'Test Money Plant'


def test_local_api_rejects_invalid_profile_range(monkeypatch, tmp_path):
    monkeypatch.setattr(db, 'DB_PATH', tmp_path / 'invalid-profile-test.db')
    monkeypatch.setenv('PHYTOGUARD_API_TOKEN', 'test-secret-token')
    payload = {'name': 'Invalid Plant', 'moisture_min': 400, 'moisture_max': 200}
    with TestClient(app) as client:
        response = client.post('/api/profiles', json=payload, headers={'Authorization': 'Bearer test-secret-token'})
    assert response.status_code == 422


def test_hardware_command_is_protected_and_rejects_offline_arduino(monkeypatch, tmp_path):
    monkeypatch.setattr(db, 'DB_PATH', tmp_path / 'hardware-test.db')
    monkeypatch.setenv('PHYTOGUARD_API_TOKEN', 'test-secret-token')
    headers = {'Authorization': 'Bearer test-secret-token'}
    with TestClient(app) as client:
        denied = client.post('/api/hardware/command', json={'action': 'water'})
        offline = client.post('/api/hardware/command', json={'action': 'water'}, headers=headers)
    assert denied.status_code == 401
    assert offline.status_code == 409


def test_incident_replay_returns_recent_readings_and_logged_events(monkeypatch, tmp_path):
    monkeypatch.setattr(db, 'DB_PATH', tmp_path / 'replay-test.db')
    with TestClient(app) as client:
        db.save_plant_profile({'name': 'Replay Plant', 'species': 'Epipremnum aureum'})
        profile = db.get_plant_profiles()[0]
        db.save_reading(moisture=210, light=275, ir=None)
        db.log_care_event(profile['id'], 'Watered', 'Added 100 ml')
        response = client.get(f"/api/incident-replay?plant_id={profile['id']}")
    assert response.status_code == 200
    payload = response.json()
    assert payload['record_count'] == 1
    assert payload['readings'][0]['moisture'] == 210
    assert payload['care_events'][0]['notes'] == 'Added 100 ml'
