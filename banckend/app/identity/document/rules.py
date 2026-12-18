"""Comparações entre dados extraídos do documento e dados do utilizador."""
import re
import unicodedata
from datetime import date
from difflib import SequenceMatcher


def _norm(name: str) -> str:
    name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z ]", "", name).strip()


def names_match(user_name: str, document_name: str | None, threshold: float = 0.85) -> bool:
    if not document_name:
        return False
    a, b = _norm(user_name), _norm(document_name)
    return SequenceMatcher(None, " ".join(sorted(a.split())), " ".join(sorted(b.split()))).ratio() >= threshold


def parse_expiry(value: str | None) -> date | None:
    try:
        return date.fromisoformat(value) if value else None
    except ValueError:
        return None
