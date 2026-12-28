import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    ocr_url: str
    data_access_url: str
    request_timeout: float
    log_level: str
    max_upload_bytes: int = 5 * 1024 * 1024  # 5 Mo


def get_settings() -> Settings:
    return Settings(
        ocr_url=os.getenv("OCR_URL", "http://ocr-process:8001").rstrip("/"),
        data_access_url=os.getenv("DATA_ACCESS_URL", "http://data-access:5000").rstrip("/"),
        request_timeout=float(os.getenv("REQUEST_TIMEOUT", "5.0")),
        log_level=os.getenv("LOG_LEVEL", "INFO").upper(),
    )
