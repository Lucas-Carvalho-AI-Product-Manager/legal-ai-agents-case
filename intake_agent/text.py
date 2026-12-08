"""Text normalization and PII redaction (LGPD-minded).

Personal identifiers are masked before any text leaves the firm's
environment (e.g. is sent to an LLM API) or is stored in logs.
"""

from __future__ import annotations

import re
import unicodedata

CPF_RE = re.compile(r"\b\d{3}\.?\d{3}\.?\d{3}-?\d{2}\b")
EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
PHONE_RE = re.compile(r"(?<![\w/])(?:\(?\d{2}\)?\s?)?9?\d{4}-?\d{4}\b")


def normalize(text: str) -> str:
    """Lowercase and strip accents so 'Suspensão' matches 'suspensao'."""
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def redact(text: str) -> str:
    text = CPF_RE.sub("[CPF]", text)
    text = EMAIL_RE.sub("[EMAIL]", text)
    text = PHONE_RE.sub("[TELEFONE]", text)
    return text
