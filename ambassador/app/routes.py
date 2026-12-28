import logging
from typing import Any, Optional
from urllib.parse import quote

import httpx
from fastapi import APIRouter, Depends, File, Query, Request, UploadFile
from fastapi.responses import JSONResponse

from app.config import Settings, get_settings
from app.schemas import ProductCreateRequest, ProductUpdateRequest, ScanCodeRequest

logger = logging.getLogger("ambassador")

ALLOWED_MIME_TYPES = {
    "image/png",
    "image/jpeg",
    "image/jpg",
    "image/webp",
}

router = APIRouter()


def get_http_client(request: Request) -> httpx.AsyncClient:
    return request.app.state.http_client


def _extract_error(response: httpx.Response, fallback: str) -> str:
    try:
        payload = response.json()
        if isinstance(payload, dict):
            return str(payload.get("error") or payload.get("detail") or payload.get("message") or fallback)
    except ValueError:
        pass
    return fallback


def _normalize_product(raw: Any) -> Any:
    if not isinstance(raw, dict):
        return raw
    return {
        "id": raw.get("id"),
        "code": raw.get("code"),
        "type_code": raw.get("type_code") or raw.get("typeCode"),
        "nom": raw.get("nom"),
        "description": raw.get("description"),
        "prix": raw.get("prix"),
        "stock": raw.get("stock"),
        "created_at": raw.get("created_at") or raw.get("createdAt"),
        "updated_at": raw.get("updated_at") or raw.get("updatedAt"),
    }


def _normalize_scan(raw: Any) -> Any:
    if not isinstance(raw, dict):
        return raw
    return {
        "id": raw.get("id"),
        "code_lu": raw.get("code_lu") or raw.get("codeLu"),
        "type_code": raw.get("type_code") or raw.get("typeCode"),
        "statut": raw.get("statut"),
        "source": raw.get("source"),
        "produit_id": raw.get("produit_id") if "produit_id" in raw else raw.get("produitId"),
        "scanned_at": raw.get("scanned_at") or raw.get("scannedAt"),
    }


async def _log_scan(
    client: httpx.AsyncClient,
    settings: Settings,
    *,
    code_lu: str,
    type_code: str,
    statut: str,
    source: str,
    produit_id: Optional[int],
) -> None:
    payload = {
        "codeLu": code_lu,
        "typeCode": type_code,
        "statut": statut,
        "source": source,
        "produitId": produit_id,
    }
    try:
        resp = await client.post(f"{settings.data_access_url}/api/scans", json=payload)
        if resp.status_code >= 400:
            logger.warning("Échec journalisation scan (%s): %s", resp.status_code, resp.text)
    except httpx.RequestError as exc:
        logger.warning("Impossible d'enregistrer l'historique du scan: %s", exc)


async def _lookup_and_log(
    client: httpx.AsyncClient,
    settings: Settings,
    *,
    code: str,
    code_type: str,
    source: str,
    ocr_filter: Optional[str] = None,
    ocr_engine: Optional[str] = None,
) -> JSONResponse:
    encoded_code = quote(code, safe="")
    try:
        da_resp = await client.get(f"{settings.data_access_url}/api/products/{encoded_code}")
    except httpx.RequestError as exc:
        logger.error("Erreur appel data-access: %s", exc)
        return JSONResponse(status_code=502, content={"error": "Service Data Access indisponible"})

    if da_resp.status_code >= 500:
        logger.error("data-access a retourné %s", da_resp.status_code)
        return JSONResponse(status_code=502, content={"error": "Erreur interne du service Data Access"})

    if da_resp.status_code == 404:
        await _log_scan(
            client,
            settings,
            code_lu=code,
            type_code=code_type,
            statut="NOT_FOUND",
            source=source,
            produit_id=None,
        )
        not_found_body: dict[str, Any] = {
            "error": "Produit inconnu en base",
            "source": source,
            "code": code,
            "type": code_type,
        }
        if ocr_filter is not None:
            not_found_body["filter"] = ocr_filter
        if ocr_engine is not None:
            not_found_body["engine"] = ocr_engine
        return JSONResponse(status_code=404, content=not_found_body)

    if da_resp.status_code != 200:
        return JSONResponse(
            status_code=da_resp.status_code,
            content={"error": _extract_error(da_resp, "Erreur lors de la recherche produit")},
        )

    da_data = da_resp.json()
    product = _normalize_product(da_data.get("product"))
    cache_hit = bool(da_data.get("cache_hit") if "cache_hit" in da_data else da_data.get("cacheHit", False))
    produit_id = product.get("id") if isinstance(product, dict) else None

    await _log_scan(
        client,
        settings,
        code_lu=code,
        type_code=code_type,
        statut="FOUND",
        source=source,
        produit_id=produit_id,
    )

    body: dict[str, Any] = {
        "status": "ok",
        "source": source,
        "code": code,
        "type": code_type,
        "cache_hit": cache_hit,
        "product": product,
    }
    if ocr_filter is not None:
        body["filter"] = ocr_filter
    if ocr_engine is not None:
        body["engine"] = ocr_engine

    return JSONResponse(status_code=200, content=body)


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post("/scan/image")
async def scan_image(
    file: UploadFile = File(...),
    settings: Settings = Depends(get_settings),
    client: httpx.AsyncClient = Depends(get_http_client),
) -> JSONResponse:
    content_type = (file.content_type or "").lower()
    if content_type not in ALLOWED_MIME_TYPES:
        return JSONResponse(
            status_code=400,
            content={"error": "Format d'image non supporté (PNG, JPEG ou WEBP requis)"},
        )

    content = await file.read()
    if not content:
        return JSONResponse(status_code=400, content={"error": "Fichier image vide"})
    if len(content) > settings.max_upload_bytes:
        return JSONResponse(
            status_code=400,
            content={"error": "Fichier trop volumineux (taille maximale : 5 Mo)"},
        )

    filename = file.filename or "upload.png"
    try:
        ocr_resp = await client.post(
            f"{settings.ocr_url}/decode",
            files={"file": (filename, content, content_type)},
        )
    except httpx.RequestError as exc:
        logger.error("Erreur appel ocr-process: %s", exc)
        return JSONResponse(status_code=502, content={"error": "Service OCR indisponible"})

    if ocr_resp.status_code >= 500:
        logger.error("ocr-process a retourné %s", ocr_resp.status_code)
        return JSONResponse(status_code=502, content={"error": "Erreur interne du service OCR"})

    if ocr_resp.status_code in (400, 422):
        fallback = "Code non détecté" if ocr_resp.status_code == 422 else "Image ou checksum invalide"
        return JSONResponse(
            status_code=ocr_resp.status_code,
            content={"error": _extract_error(ocr_resp, fallback)},
        )

    if ocr_resp.status_code != 200:
        return JSONResponse(
            status_code=502,
            content={"error": "Réponse inattendue du service OCR"},
        )

    ocr_data = ocr_resp.json()
    code = str(ocr_data.get("normalized_value") or ocr_data.get("raw_value") or "").strip()
    code_type = str(ocr_data.get("type") or "QR").upper()
    if not code:
        return JSONResponse(status_code=422, content={"error": "Code non détecté"})

    return await _lookup_and_log(
        client,
        settings,
        code=code,
        code_type=code_type,
        source="IMAGE",
        ocr_filter=ocr_data.get("filter"),
        ocr_engine=ocr_data.get("engine"),
    )


@router.post("/scan/code")
async def scan_code(
    payload: ScanCodeRequest,
    settings: Settings = Depends(get_settings),
    client: httpx.AsyncClient = Depends(get_http_client),
) -> JSONResponse:
    cleaned = payload.code.strip()
    if not cleaned:
        return JSONResponse(status_code=400, content={"error": "Le code saisi ne peut pas être vide"})

    inferred_type = payload.type or ("EAN13" if cleaned.isdigit() and len(cleaned) == 13 else "QR")
    validate_body: dict[str, Any] = {"code": cleaned, "type": inferred_type}

    try:
        ocr_resp = await client.post(f"{settings.ocr_url}/validate", json=validate_body)
    except httpx.RequestError as exc:
        logger.error("Erreur appel ocr-process/validate: %s", exc)
        return JSONResponse(status_code=502, content={"error": "Service OCR indisponible"})

    if ocr_resp.status_code >= 500:
        return JSONResponse(status_code=502, content={"error": "Erreur interne du service OCR"})

    if ocr_resp.status_code == 400:
        return JSONResponse(
            status_code=400,
            content={"error": _extract_error(ocr_resp, "Code ou checksum invalide")},
        )

    if ocr_resp.status_code != 200:
        return JSONResponse(status_code=502, content={"error": "Réponse inattendue du service OCR"})

    val_data = ocr_resp.json()
    normalized_code = str(val_data.get("normalized_value") or cleaned)
    code_type = str(val_data.get("type") or inferred_type).upper()

    return await _lookup_and_log(
        client,
        settings,
        code=normalized_code,
        code_type=code_type,
        source="MANUAL",
    )


@router.get("/products")
async def list_products(
    settings: Settings = Depends(get_settings),
    client: httpx.AsyncClient = Depends(get_http_client),
) -> JSONResponse:
    try:
        resp = await client.get(f"{settings.data_access_url}/api/products")
    except httpx.RequestError as exc:
        logger.error("Erreur appel GET /api/products: %s", exc)
        return JSONResponse(status_code=502, content={"error": "Service Data Access indisponible"})

    if resp.status_code >= 500:
        return JSONResponse(status_code=502, content={"error": "Erreur interne du service Data Access"})
    if resp.status_code == 200:
        data = resp.json()
        return JSONResponse(status_code=200, content=[_normalize_product(p) for p in data])
    return JSONResponse(status_code=resp.status_code, content=resp.json())


@router.post("/products")
async def create_product(
    payload: ProductCreateRequest,
    settings: Settings = Depends(get_settings),
    client: httpx.AsyncClient = Depends(get_http_client),
) -> JSONResponse:
    da_payload = {
        "code": payload.code,
        "typeCode": payload.type_code,
        "nom": payload.nom,
        "description": payload.description,
        "prix": payload.prix,
        "stock": payload.stock,
    }
    try:
        resp = await client.post(
            f"{settings.data_access_url}/api/products",
            json=da_payload,
        )
    except httpx.RequestError as exc:
        logger.error("Erreur appel POST /api/products: %s", exc)
        return JSONResponse(status_code=502, content={"error": "Service Data Access indisponible"})

    if resp.status_code >= 500:
        return JSONResponse(status_code=502, content={"error": "Erreur interne du service Data Access"})
    if resp.status_code == 201:
        return JSONResponse(status_code=201, content=_normalize_product(resp.json()))
    return JSONResponse(status_code=resp.status_code, content=resp.json())


@router.put("/products/{code:path}")
async def update_product(
    code: str,
    payload: ProductUpdateRequest,
    settings: Settings = Depends(get_settings),
    client: httpx.AsyncClient = Depends(get_http_client),
) -> JSONResponse:
    encoded_code = quote(code, safe="")
    try:
        resp = await client.put(
            f"{settings.data_access_url}/api/products/{encoded_code}",
            json=payload.model_dump(),
        )
    except httpx.RequestError as exc:
        logger.error("Erreur appel PUT /api/products/%s: %s", code, exc)
        return JSONResponse(status_code=502, content={"error": "Service Data Access indisponible"})

    if resp.status_code >= 500:
        return JSONResponse(status_code=502, content={"error": "Erreur interne du service Data Access"})
    if resp.status_code == 200:
        return JSONResponse(status_code=200, content=_normalize_product(resp.json()))
    return JSONResponse(status_code=resp.status_code, content=resp.json())


@router.get("/scans/history")
async def scans_history(
    limit: int = Query(default=50, ge=1, le=200),
    settings: Settings = Depends(get_settings),
    client: httpx.AsyncClient = Depends(get_http_client),
) -> JSONResponse:
    try:
        resp = await client.get(f"{settings.data_access_url}/api/scans", params={"limit": limit})
    except httpx.RequestError as exc:
        logger.error("Erreur appel GET /api/scans: %s", exc)
        return JSONResponse(status_code=502, content={"error": "Service Data Access indisponible"})

    if resp.status_code >= 500:
        return JSONResponse(status_code=502, content={"error": "Erreur interne du service Data Access"})
    if resp.status_code == 200:
        data = resp.json()
        return JSONResponse(status_code=200, content=[_normalize_scan(s) for s in data])
    return JSONResponse(status_code=resp.status_code, content=resp.json())
