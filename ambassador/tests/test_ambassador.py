from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.routes import get_http_client


def make_test_client(handler) -> TestClient:
    app = create_app()
    transport = httpx.MockTransport(handler)
    mock_client = httpx.AsyncClient(transport=transport)
    app.dependency_overrides[get_http_client] = lambda: mock_client
    return TestClient(app)


SAMPLE_PRODUCT_DA = {
    "id": 42,
    "code": "3017620422003",
    "typeCode": "EAN13",
    "nom": "Pâte à tartiner 400g",
    "description": "Pot verre",
    "prix": 3.49,
    "stock": 25,
}


def test_health() -> None:
    client = make_test_client(lambda req: httpx.Response(200))
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_scan_image_nominal_cache_miss_and_logs_scan() -> None:
    logged_scans: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/decode":
            return httpx.Response(
                200,
                json={
                    "detected": True,
                    "type": "EAN13",
                    "raw_value": "3017620422003",
                    "normalized_value": "3017620422003",
                    "valid": True,
                    "filter": "Grayscale",
                    "engine": "pyzbar",
                },
            )
        if request.url.path == "/api/products/3017620422003":
            return httpx.Response(200, json={"cacheHit": False, "product": SAMPLE_PRODUCT_DA})
        if request.url.path == "/api/scans" and request.method == "POST":
            import json
            logged_scans.append(json.loads(request.content.decode()))
            return httpx.Response(201, json={"id": 1})
        raise AssertionError(f"Unexpected request: {request.method} {request.url}")

    client = make_test_client(handler)
    resp = client.post(
        "/scan/image",
        files={"file": ("code.png", b"\x89PNG\r\n\x1a\nfake", "image/png")},
    )

    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["source"] == "IMAGE"
    assert data["code"] == "3017620422003"
    assert data["type"] == "EAN13"
    assert data["filter"] == "Grayscale"
    assert data["engine"] == "pyzbar"
    assert data["cache_hit"] is False
    assert data["product"]["id"] == 42

    assert len(logged_scans) == 1
    assert logged_scans[0] == {
        "codeLu": "3017620422003",
        "typeCode": "EAN13",
        "statut": "FOUND",
        "source": "IMAGE",
        "produitId": 42,
    }


def test_scan_image_cache_hit_still_logs_scan() -> None:
    logged_scans: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/decode":
            return httpx.Response(
                200,
                json={"type": "EAN13", "normalized_value": "3017620422003", "filter": "CLAHE", "engine": "zxing"},
            )
        if request.url.path == "/api/products/3017620422003":
            return httpx.Response(200, json={"cacheHit": True, "product": SAMPLE_PRODUCT_DA})
        if request.url.path == "/api/scans":
            import json
            logged_scans.append(json.loads(request.content.decode()))
            return httpx.Response(201, json={"id": 2})
        raise AssertionError(f"Unexpected request: {request.url}")

    client = make_test_client(handler)
    resp = client.post("/scan/image", files={"file": ("code.jpg", b"fakejpg", "image/jpeg")})

    assert resp.status_code == 200
    assert resp.json()["cache_hit"] is True
    assert len(logged_scans) == 1
    assert logged_scans[0]["statut"] == "FOUND"


def test_scan_image_rejects_invalid_mime() -> None:
    client = make_test_client(lambda req: httpx.Response(200))
    resp = client.post("/scan/image", files={"file": ("doc.txt", b"hello", "text/plain")})
    assert resp.status_code == 400
    assert "error" in resp.json()


def test_scan_image_rejects_empty_and_oversized() -> None:
    client = make_test_client(lambda req: httpx.Response(200))

    empty_resp = client.post("/scan/image", files={"file": ("empty.png", b"", "image/png")})
    assert empty_resp.status_code == 400

    big_resp = client.post("/scan/image", files={"file": ("big.png", b"a" * (5 * 1024 * 1024 + 1), "image/png")})
    assert big_resp.status_code == 400


@pytest.mark.parametrize("status_code,msg", [(422, "Aucun code détecté"), (400, "Checksum EAN13 invalide")])
def test_scan_image_relays_ocr_errors(status_code: int, msg: str) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/decode":
            return httpx.Response(status_code, json={"error": msg})
        raise AssertionError(f"Unexpected request: {request.url}")

    client = make_test_client(handler)
    resp = client.post("/scan/image", files={"file": ("bad.png", b"fake", "image/png")})
    assert resp.status_code == status_code
    assert resp.json()["error"] == msg


def test_scan_image_product_not_found_logs_not_found() -> None:
    logged_scans: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/decode":
            return httpx.Response(200, json={"type": "QR", "normalized_value": "QR-INCONNU-99", "filter": "Otsu", "engine": "pyzbar"})
        if request.url.path == "/api/products/QR-INCONNU-99":
            return httpx.Response(404, json={"error": "Not found"})
        if request.url.path == "/api/scans":
            import json
            logged_scans.append(json.loads(request.content.decode()))
            return httpx.Response(201, json={"id": 3})
        raise AssertionError(f"Unexpected request: {request.url}")

    client = make_test_client(handler)
    resp = client.post("/scan/image", files={"file": ("qr.webp", b"fakewebp", "image/webp")})

    assert resp.status_code == 404
    assert resp.json()["code"] == "QR-INCONNU-99"
    assert len(logged_scans) == 1
    assert logged_scans[0]["statut"] == "NOT_FOUND"
    assert logged_scans[0]["produitId"] is None


def test_scan_image_returns_502_when_ocr_down() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("Connection refused", request=request)

    client = make_test_client(handler)
    resp = client.post("/scan/image", files={"file": ("ok.png", b"fake", "image/png")})
    assert resp.status_code == 502


def test_scan_code_nominal_and_invalid() -> None:
    logged_scans: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/validate":
            import json
            body = json.loads(request.content.decode())
            if body["code"] == "0000000000001":
                return httpx.Response(400, json={"error": "Checksum EAN13 invalide"})
            return httpx.Response(200, json={"valid": True, "type": "EAN13", "normalized_value": "3017620422003"})
        if request.url.path == "/api/products/3017620422003":
            return httpx.Response(200, json={"cacheHit": True, "product": SAMPLE_PRODUCT_DA})
        if request.url.path == "/api/scans":
            import json
            logged_scans.append(json.loads(request.content.decode()))
            return httpx.Response(201, json={"id": 4})
        raise AssertionError(f"Unexpected request: {request.url}")

    client = make_test_client(handler)

    ok_resp = client.post("/scan/code", json={"code": "3017620422003", "type": "EAN13"})
    assert ok_resp.status_code == 200
    assert ok_resp.json()["source"] == "MANUAL"
    assert ok_resp.json()["cache_hit"] is True
    assert logged_scans[0]["source"] == "MANUAL"

    bad_resp = client.post("/scan/code", json={"code": "0000000000001", "type": "EAN13"})
    assert bad_resp.status_code == 400
    assert "Checksum" in bad_resp.json()["error"]

    empty_resp = client.post("/scan/code", json={"code": "   "})
    assert empty_resp.status_code == 400


def test_products_crud_and_history_relays() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/products" and request.method == "GET":
            return httpx.Response(200, json=[SAMPLE_PRODUCT_DA])
        if request.url.path == "/api/products" and request.method == "POST":
            return httpx.Response(201, json=SAMPLE_PRODUCT_DA)
        if request.url.path == "/api/products/3017620422003" and request.method == "PUT":
            return httpx.Response(200, json={**SAMPLE_PRODUCT_DA, "prix": 3.99})
        if request.url.path == "/api/scans" and request.method == "GET":
            assert request.url.params.get("limit") == "20"
            return httpx.Response(200, json=[{"id": 1, "codeLu": "3017620422003", "typeCode": "EAN13", "statut": "FOUND", "source": "IMAGE"}])
        raise AssertionError(f"Unexpected request: {request.method} {request.url}")

    client = make_test_client(handler)

    assert client.get("/products").status_code == 200
    assert client.post(
        "/products",
        json={
            "code": "3017620422003",
            "type_code": "EAN13",
            "nom": "Pâte à tartiner 400g",
            "description": "Pot verre",
            "prix": 3.49,
            "stock": 25,
        },
    ).status_code == 201
    put_resp = client.put(
        "/products/3017620422003",
        json={"nom": "Pâte à tartiner 400g", "description": "Pot verre", "prix": 3.99, "stock": 25},
    )
    assert put_resp.status_code == 200
    assert put_resp.json()["prix"] == 3.99

    hist_resp = client.get("/scans/history?limit=20")
    assert hist_resp.status_code == 200
    assert len(hist_resp.json()) == 1
