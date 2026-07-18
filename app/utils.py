import hashlib
import math
import re
import unicodedata
from typing import Any


_WHITESPACE = re.compile(r"\s+")
_NON_ATC = re.compile(r"[^A-Z0-9]")
_TURKISH_TRANSLATION = str.maketrans({"ı": "i", "İ": "I"})


def is_missing(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    return str(value).strip().lower() in {"", "nan", "none", "null", "nat"}


def clean_text(value: Any) -> str | None:
    if is_missing(value):
        return None
    return _WHITESPACE.sub(" ", str(value).strip())


def normalize_text(value: Any) -> str:
    cleaned = clean_text(value)
    if not cleaned:
        return ""
    translated = cleaned.translate(_TURKISH_TRANSLATION).lower()
    decomposed = unicodedata.normalize("NFKD", translated)
    ascii_like = "".join(char for char in decomposed if not unicodedata.combining(char))
    return _WHITESPACE.sub(" ", ascii_like).strip()


def normalize_atc(value: Any) -> str:
    cleaned = clean_text(value)
    return _NON_ATC.sub("", cleaned.upper()) if cleaned else ""


def stable_id(*parts: Any, prefix: str = "") -> str:
    payload = "|".join(normalize_text(part) for part in parts)
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]
    return f"{prefix}{digest}"


def unique_nonempty(values: list[str]) -> list[str]:
    return list(dict.fromkeys(value for value in values if value))

