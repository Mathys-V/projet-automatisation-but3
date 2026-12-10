import re


def normalize_symbology(raw_type: str) -> str:
    """Normalise le nom de symbologie retourné par pyzbar ou zxingcpp vers 'QR' ou 'EAN13'."""
    t = (raw_type or "").strip().upper().replace("-", "").replace("_", "")
    if "QR" in t:
        return "QR"
    if "EAN13" in t:
        return "EAN13"
    return t


def is_valid_ean13_checksum(code: str) -> bool:
    """Vérifie qu'un code EAN-13 comporte 13 chiffres et respecte la clé modulo 10."""
    if not re.fullmatch(r"\d{13}", code):
        return False
    total = sum(int(ch) * (1 if idx % 2 == 0 else 3) for idx, ch in enumerate(code[:12]))
    expected_check = (10 - (total % 10)) % 10
    return expected_check == int(code[12])


def validate_and_normalize(raw_value: str, code_type: str) -> tuple[bool, str, str, str | None]:
    """
    Valide et normalise un code brut.
    Retourne (is_valid, normalized_type, normalized_value, error_message).
    """
    norm_type = normalize_symbology(code_type)
    value = (raw_value or "").strip()

    if not value:
        return False, norm_type, value, "Valeur du code vide."

    if norm_type == "EAN13":
        if not is_valid_ean13_checksum(value):
            return False, "EAN13", value, "Code EAN-13 invalide (13 chiffres et clé modulo 10 requis)."
        return True, "EAN13", value, None

    if norm_type == "QR":
        if len(value) > 255:
            return False, "QR", value, "Contenu QR Code trop long (max 255 caractères)."
        return True, "QR", value, None

    return False, norm_type, value, f"Symbologie '{code_type}' non supportée (QR ou EAN13 uniquement)."
