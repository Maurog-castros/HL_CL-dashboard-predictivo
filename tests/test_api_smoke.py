from fastapi.testclient import TestClient

from backend.app.main import create_application


def test_healthcheck_returns_ok() -> None:
    client = TestClient(create_application())

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_prediction_handles_missing_stacking_deadline() -> None:
    client = TestClient(create_application())

    response = client.post(
        "/api/v1/predictions/shipment-risk",
        json={
            "bl_number": "MEDUWH066872",
            "origin_port": "CNSHA",
            "destination_port": "CLSAI",
            "eta": None,
            "etd": None,
            "stacking_deadline": None,
        },
    )

    assert response.status_code == 200
    assert response.json()["risk_level"] == "unknown"
