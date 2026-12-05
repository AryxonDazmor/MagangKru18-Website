import json
from pathlib import Path
from fastapi.testclient import TestClient
from app.main import app
from app import dashboard_compat

EXAMPLES_DIR = Path(__file__).resolve().parents[2] / "docs" / "contract" / "examples"
HEADERS = {"X-API-Key": "changeme-dev-key"}


def test_dashboard_websocket_receives_mapped_telemetry():
    telemetry = json.loads((EXAMPLES_DIR / "telemetry.json").read_text(encoding="utf-8"))
    with TestClient(app) as client:
        with client.websocket_connect("/ws/dashboard") as ws:
            resp = client.post("/api/v1/ingest/telemetry", json=telemetry, headers=HEADERS)
            assert resp.status_code == 200
            msg = ws.receive_json()
            assert msg["type"] == "telemetry_update"
            assert msg["data"]["latitude"] == telemetry["lat"]
            assert msg["data"]["longitude"] == telemetry["lon"]
            assert msg["data"]["speed"] == telemetry["sog_ms"]
            assert msg["data"]["heading"] == telemetry["cog_deg"]


def test_image_upload_list_and_serve(tmp_path, monkeypatch):
    monkeypatch.setattr(dashboard_compat, "STORAGE_DIR", tmp_path)
    monkeypatch.setattr(dashboard_compat, "INDEX_FILE", tmp_path / "index.json")

    with TestClient(app) as client:
        r_empty = client.get("/api/v1/images/?image_type=SURFACE&limit=1")
        assert r_empty.status_code == 200
        assert r_empty.json() == []

        r_up = client.post(
            "/api/v1/images/upload",
            data={"image_type": "SURFACE"},
            files={"file": ("sample.jpg", b"\xff\xd8\xff\xe0fakejpeg", "image/jpeg")},
        )
        assert r_up.status_code == 200
        img_id = r_up.json()["id"]

        r_list = client.get("/api/v1/images/?image_type=SURFACE&limit=1")
        assert r_list.status_code == 200
        assert len(r_list.json()) == 1
        assert r_list.json()[0]["id"] == img_id

        r_file = client.get(f"/api/v1/images/{img_id}/file")
        assert r_file.status_code == 200
        assert r_file.content.startswith(b"\xff\xd8\xff")
