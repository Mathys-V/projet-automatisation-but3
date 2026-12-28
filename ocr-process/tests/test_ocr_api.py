from pathlib import Path
import numpy as np
import cv2
from fastapi.testclient import TestClient

from app.main import app
from app.validator import is_valid_ean13_checksum, validate_and_normalize

client = TestClient(app)
ASSETS_DIR = Path(__file__).parent / "assets"


def test_health():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_ean13_checksum():
    assert is_valid_ean13_checksum("3017620422003") is True
    assert is_valid_ean13_checksum("3017620422004") is False
    assert is_valid_ean13_checksum("12345") is False


def test_validate_endpoint():
    ok = client.post("/validate", json={"code": " 3017620422003 ", "type": "EAN13"})
    assert ok.status_code == 200
    assert ok.json()["normalized_value"] == "3017620422003"

    bad = client.post("/validate", json={"code": "3017620422009", "type": "EAN13"})
    assert bad.status_code == 400

    qr_ok = client.post("/validate", json={"code": "https://iut-amiens.fr/r5a7", "type": "QR"})
    assert qr_ok.status_code == 200
    assert qr_ok.json()["type"] == "QR"


def test_decode_corrupted_file_returns_400():
    res = client.post("/decode", files={"file": ("bad.jpg", b"not-an-image", "image/jpeg")})
    assert res.status_code == 400


def test_decode_blank_image_returns_422():
    blank = np.full((200, 200, 3), 255, dtype=np.uint8)
    _, buf = cv2.imencode(".png", blank)
    res = client.post("/decode", files={"file": ("blank.png", buf.tobytes(), "image/png")})
    assert res.status_code == 422


def test_decode_real_assets():
    qr_path = ASSETS_DIR / "qr-code.png"
    assert qr_path.exists()
    with open(qr_path, "rb") as f:
        res_qr = client.post("/decode", files={"file": ("qr-code.png", f.read(), "image/png")})
    assert res_qr.status_code == 200
    data_qr = res_qr.json()
    assert data_qr["detected"] is True
    assert data_qr["type"] == "QR"
    assert data_qr["valid"] is True

    bar_path = ASSETS_DIR / "code-barre.jpg"
    assert bar_path.exists()
    with open(bar_path, "rb") as f:
        res_bar = client.post("/decode", files={"file": ("code-barre.jpg", f.read(), "image/jpeg")})
    assert res_bar.status_code == 200
    data_bar = res_bar.json()
    assert data_bar["detected"] is True
    assert data_bar["type"] == "EAN13"
    assert data_bar["valid"] is True
