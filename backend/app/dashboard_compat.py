from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from fastapi import APIRouter, FastAPI, File, Form, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse

router = APIRouter(tags=["Dashboard Compatibility"])
STORAGE_DIR = Path(__file__).resolve().parent.parent / "storage" / "images"
INDEX_FILE = STORAGE_DIR / "index.json"

_dashboard_clients: set[WebSocket] = set()


def _load_index() -> list[dict[str, Any]]:
    if not INDEX_FILE.exists():
        return []
    return json.loads(INDEX_FILE.read_text(encoding="utf-8"))


def _save_index(items: list[dict[str, Any]]) -> None:
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    INDEX_FILE.write_text(json.dumps(items, indent=2), encoding="utf-8")


def to_dashboard_telemetry(payload: dict[str, Any]) -> dict[str, Any]:
    """Map contract telemetry payload to the format expected by src/App.jsx & LeftPanel.jsx.
    Note: LeftPanel.jsx multiplies telemetry.speed by 3.6 (km/h) and 1.94384 (knots),
    so speed must be provided in m/s (sog_ms).
    """
    return {
        "type": "telemetry_update",
        "data": {
            "latitude": payload.get("latitude", payload.get("lat")),
            "longitude": payload.get("longitude", payload.get("lon")),
            "speed": payload.get("speed", payload.get("sog_ms", 0.0)),
            "heading": payload.get("heading", payload.get("cog_deg", payload.get("heading_deg", 0.0))),
            "battery_voltage": payload.get("battery_voltage", payload.get("battery_v")),
            "battery_remaining": payload.get("battery_remaining", payload.get("battery_pct")),
        },
    }


async def broadcast_dashboard_telemetry(payload: dict[str, Any]) -> None:
    message = to_dashboard_telemetry(payload)
    stale: list[WebSocket] = []
    for ws in list(_dashboard_clients):
        try:
            await ws.send_json(message)
        except Exception:
            stale.append(ws)
    for ws in stale:
        _dashboard_clients.discard(ws)


@router.websocket("/ws/dashboard")
async def dashboard_ws(websocket: WebSocket) -> None:
    await websocket.accept()
    _dashboard_clients.add(websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        _dashboard_clients.discard(websocket)


@router.get("/api/v1/images/")
def list_images(image_type: str | None = None, limit: int = 1) -> list[dict[str, Any]]:
    items = _load_index()
    if image_type:
        target = image_type.strip().upper()
        items = [item for item in items if str(item.get("image_type", "")).upper() == target]
    items.sort(key=lambda item: item.get("timestamp", 0), reverse=True)
    return items[: max(1, limit)]


@router.get("/api/v1/images/{image_id}/file")
def get_image_file(image_id: int) -> FileResponse:
    items = _load_index()
    match = next((item for item in items if item.get("id") == image_id), None)
    if not match:
        raise HTTPException(status_code=404, detail="Image metadata not found")
    file_path = STORAGE_DIR / match["filename"]
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Image file not found")
    return FileResponse(file_path, media_type="image/jpeg")


@router.post("/api/v1/images/upload")
async def upload_image(
    image_type: str = Form(..., description="SURFACE or UNDERWATER"),
    file: UploadFile = File(...),
) -> dict[str, Any]:
    STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    items = _load_index()
    next_id = max((item["id"] for item in items), default=0) + 1
    normalized_type = image_type.strip().upper()
    ext = Path(file.filename or "capture.jpg").suffix or ".jpg"
    filename = f"{next_id}_{normalized_type.lower()}{ext}"
    (STORAGE_DIR / filename).write_bytes(await file.read())

    record = {
        "id": next_id,
        "image_type": normalized_type,
        "filename": filename,
        "timestamp": int(time.time() * 1000),
    }
    items.append(record)
    _save_index(items)
    return record


def setup_dashboard_compat(app: FastAPI) -> None:
    app.include_router(router)
