#!/usr/bin/env python3
"""
Tests d'intégration bout-en-bout (E2E) sur le point d'entrée unique http://localhost:8080.
Utilise uniquement la bibliothèque standard Python (aucune dépendance externe).

Usage :
    python tests/e2e_test.py
    BASE_URL=http://localhost:8080 python tests/e2e_test.py
"""

import json
import mimetypes
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

BASE_URL = os.getenv("BASE_URL", "http://localhost:8080").rstrip("/")
ASSETS_DIR = Path(__file__).resolve().parent.parent / "ocr-process" / "tests" / "assets"

passed = 0
failed = 0


def request(method: str, path: str, *, json_body=None, raw_body: bytes | None = None, headers: dict | None = None):
    url = f"{BASE_URL}{path}"
    req_headers = dict(headers or {})
    data = raw_body
    if json_body is not None:
        data = json.dumps(json_body).encode("utf-8")
        req_headers["Content-Type"] = "application/json"

    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            return resp.status, body, dict(resp.headers)
    except urllib.error.HTTPError as err:
        body = err.read().decode("utf-8", errors="replace")
        return err.code, body, dict(err.headers)


def build_multipart(field_name: str, filename: str, content: bytes, content_type: str) -> tuple[bytes, str]:
    boundary = f"----QrE2EBoundary{uuid.uuid4().hex}"
    parts = [
        f"--{boundary}\r\n".encode(),
        f'Content-Disposition: form-data; name="{field_name}"; filename="{filename}"\r\n'.encode(),
        f"Content-Type: {content_type}\r\n\r\n".encode(),
        content,
        f"\r\n--{boundary}--\r\n".encode(),
    ]
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def check(name: str, condition: bool, detail: str = "") -> None:
    global passed, failed
    if condition:
        passed += 1
        print(f"  [PASS] {name}")
    else:
        failed += 1
        msg = f" — {detail}" if detail else ""
        print(f"  [FAIL] {name}{msg}")


def main() -> int:
    print(f"=== Tests E2E sur {BASE_URL} ===\n")

    # 1. IHM statique accessible sur :8080
    status, body, _ = request("GET", "/")
    check("GET / sert l'IHM HTML (200)", status == 200 and "Scanner QR / EAN13" in body, f"status={status}")

    # 2. Healthcheck Ambassador via proxy /api/health
    status, body, _ = request("GET", "/api/health")
    check("GET /api/health répond 200 ok", status == 200 and '"ok"' in body, f"status={status} body={body}")

    # 3. Liste des produits initiaux
    status, body, _ = request("GET", "/api/products")
    check("GET /api/products répond 200 (liste JSON)", status == 200 and body.strip().startswith("["), f"status={status}")

    # 4. Création d'un produit de test (QR unique)
    test_code = f"QR-E2E-{int(time.time())}"
    status, body, _ = request(
        "POST",
        "/api/products",
        json_body={
            "code": test_code,
            "type_code": "QR",
            "nom": "Produit Test E2E",
            "description": "Créé par tests/e2e_test.py",
            "prix": 12.50,
            "stock": 10,
        },
    )
    check("POST /api/products crée le produit (201)", status == 201, f"status={status} body={body}")

    # 5. Doublon produit -> 409
    status, body, _ = request(
        "POST",
        "/api/products",
        json_body={
            "code": test_code,
            "type_code": "QR",
            "nom": "Doublon",
            "prix": 1.0,
            "stock": 1,
        },
    )
    check("POST /api/products doublon retourne 409", status == 409, f"status={status} body={body}")

    # 6. Scan manuel sur produit créé (Cache HIT ou MISS selon write-through) + 2e appel garanti Cache HIT
    status1, body1, _ = request("POST", "/api/scan/code", json_body={"code": test_code, "type": "QR"})
    data1 = json.loads(body1) if body1.startswith("{") else {}
    check("POST /api/scan/code trouve le produit (200)", status1 == 200 and data1.get("code") == test_code, f"status={status1} body={body1}")

    status2, body2, _ = request("POST", "/api/scan/code", json_body={"code": test_code, "type": "QR"})
    data2 = json.loads(body2) if body2.startswith("{") else {}
    check("2e POST /api/scan/code sert depuis le cache (cache_hit=true)", status2 == 200 and data2.get("cache_hit") is True, f"body={body2}")

    # 7. Mise à jour produit -> invalidation cache -> scan suivant doit être Cache MISS avec nouveau prix
    encoded = urllib.parse.quote(test_code, safe="")
    status, body, _ = request(
        "PUT",
        f"/api/products/{encoded}",
        json_body={
            "nom": "Produit Test E2E Modifié",
            "description": "Prix mis à jour",
            "prix": 19.99,
            "stock": 5,
        },
    )
    check("PUT /api/products/{code} met à jour (200)", status == 200, f"status={status} body={body}")

    status3, body3, _ = request("POST", "/api/scan/code", json_body={"code": test_code, "type": "QR"})
    data3 = json.loads(body3) if body3.startswith("{") else {}
    check(
        "POST /api/scan/code après PUT est Cache MISS avec prix mis à jour",
        status3 == 200 and data3.get("cache_hit") is False and data3.get("product", {}).get("prix") == 19.99,
        f"body={body3}",
    )

    # 8. Scan manuel produit inexistant -> 404
    status, body, _ = request("POST", "/api/scan/code", json_body={"code": "QR-INEXISTANT-0000", "type": "QR"})
    check("POST /api/scan/code produit inconnu retourne 404", status == 404, f"status={status} body={body}")

    # 9. Scan manuel EAN13 checksum invalide -> 400
    status, body, _ = request("POST", "/api/scan/code", json_body={"code": "3017620422009", "type": "EAN13"})
    check("POST /api/scan/code checksum EAN13 invalide retourne 400", status == 400, f"status={status} body={body}")

    # 10. Upload fichier non-image -> 400
    mp_body, mp_ct = build_multipart("file", "test.txt", b"not an image", "text/plain")
    status, body, _ = request("POST", "/api/scan/image", raw_body=mp_body, headers={"Content-Type": mp_ct})
    check("POST /api/scan/image rejette MIME invalide (400)", status == 400, f"status={status} body={body}")

    # 11. Upload d'une vraie image de test si présente dans ocr-process/tests/assets/
    sample_img = ASSETS_DIR / "qr-code.png"
    if sample_img.exists():
        mime = mimetypes.guess_type(sample_img.name)[0] or "image/png"
        mp_body, mp_ct = build_multipart("file", sample_img.name, sample_img.read_bytes(), mime)
        status, body, _ = request("POST", "/api/scan/image", raw_body=mp_body, headers={"Content-Type": mp_ct})
        check(
            "POST /api/scan/image décode qr-code.png (200 ou 404 si non seedé)",
            status in (200, 404),
            f"status={status} body={body}",
        )

    # 12. Historique des scans
    status, body, _ = request("GET", "/api/scans/history?limit=10")
    hist = json.loads(body) if body.strip().startswith("[") else []
    check(
        "GET /api/scans/history retourne l'historique incluant le scan E2E",
        status == 200 and any(s.get("code_lu") == test_code for s in hist),
        f"status={status} count={len(hist)}",
    )

    print(f"\n=== Résultat : {passed} réussis, {failed} échoués ===")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
