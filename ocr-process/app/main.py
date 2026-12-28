import logging
import os
import re
from typing import Annotated

import cv2
import numpy as np
from fastapi import FastAPI, File, HTTPException, UploadFile
from pydantic import BaseModel

from app.scanner import apply_image_filters, scan_with_engines
from app.validator import validate_and_normalize

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s - OCR-PROCESS - %(levelname)s - %(message)s",
)
logger = logging.getLogger("ocr-process")

MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 Mo

app = FastAPI(title="OCR Process Service", version="1.0.0")


class ValidateRequest(BaseModel):
    code: str
    type: str


def _sanitize_log_value(value: str | None) -> str:
    """Supprime les retours à la ligne et caractères de contrôle pour éviter l'injection de logs."""
    cleaned = re.sub(r"[\r\n\t\x00-\x1f\x7f]", "_", value or "unknown")
    return cleaned[:120]


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post(
    "/validate",
    responses={
        400: {"description": "Syntaxe ou clé checksum EAN-13 invalide"},
    },
)
def validate_code(payload: ValidateRequest):
    is_valid, norm_type, norm_value, err = validate_and_normalize(payload.code, payload.type)
    if not is_valid:
        raise HTTPException(status_code=400, detail=err)
    return {
        "valid": True,
        "type": norm_type,
        "normalized_value": norm_value,
    }


@app.post(
    "/decode",
    responses={
        400: {"description": "Fichier vide, trop volumineux, corrompu ou code invalide"},
        422: {"description": "Aucun code QR ou EAN13 détecté sur l'image"},
    },
)
async def decode_image(file: Annotated[UploadFile, File()]):
    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Fichier image vide.")
    if len(raw_bytes) > MAX_IMAGE_BYTES:
        raise HTTPException(status_code=400, detail="Image trop volumineuse (max 5 Mo).")

    np_arr = np.frombuffer(raw_bytes, dtype=np.uint8)
    img = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
    if img is None:
        raise HTTPException(status_code=400, detail="Fichier image corrompu ou format non supporté.")

    used_filter = "Raw"
    scan_data = scan_with_engines(img)

    if not scan_data.get("success"):
        for filter_name, filtered_img in apply_image_filters(img):
            scan_data = scan_with_engines(filtered_img)
            if scan_data.get("success"):
                used_filter = filter_name
                break

    if not scan_data.get("success"):
        logger.warning("Aucun code détecté sur l'image '%s'", _sanitize_log_value(file.filename))
        raise HTTPException(status_code=422, detail="Aucun code QR ou EAN13 détecté sur l'image.")

    is_valid, norm_type, norm_value, err = validate_and_normalize(
        scan_data["content"], scan_data["type"]
    )
    if not is_valid:
        logger.warning("Code détecté invalide (%s): %s", norm_type, err)
        raise HTTPException(status_code=400, detail=err)

    return {
        "detected": True,
        "type": norm_type,
        "raw_value": scan_data["content"],
        "normalized_value": norm_value,
        "valid": True,
        "filter": used_filter,
        "engine": scan_data["engine"],
    }
