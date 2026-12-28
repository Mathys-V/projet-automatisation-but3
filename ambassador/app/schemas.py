from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


CodeType = Literal["QR", "EAN13"]


class ScanCodeRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=255)
    type: Optional[CodeType] = None


class ProductCreateRequest(BaseModel):
    code: str = Field(..., min_length=1, max_length=255)
    type_code: CodeType
    nom: str = Field(..., min_length=1, max_length=150)
    description: Optional[str] = None
    prix: float = Field(..., ge=0)
    stock: int = Field(default=0, ge=0)


class ProductUpdateRequest(BaseModel):
    nom: str = Field(..., min_length=1, max_length=150)
    description: Optional[str] = None
    prix: float = Field(..., ge=0)
    stock: int = Field(..., ge=0)


class ErrorResponse(BaseModel):
    error: str
    detail: Optional[Any] = None
