from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_check_pass_active():
    response = client.get("/internal/v1/passes/check", params={"plate": "А001АА161"})
    assert response.status_code == 200
    assert response.json()["isValid"] is True

def test_check_pass_not_found():
    response = client.get("/internal/v1/passes/check", params={"plate": "Х999ХХ999"})
    assert response.status_code == 404
    assert "detail" in response.json()
