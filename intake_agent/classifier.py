"""Rule-based case classifier with an optional LLM fallback.

Rules come first because they are cheap, predictable and auditable.
The LLM is only consulted when the rules are not confident, and its answer
is accepted only if it is one of the allowed labels.
"""

from __future__ import annotations

import json
import logging

from .llm import LLM
from .models import CaseType
from .text import normalize

log = logging.getLogger(__name__)

# Ordered by severity: when several types match, the most serious one wins.
KEYWORDS: list[tuple[CaseType, tuple[str, ...]]] = [
    (CaseType.DRUNK_DRIVING, ("lei seca", "bafometro", "etilometro", "alcool", "recusei o teste", "recusa")),
    (CaseType.LICENSE_REVOCATION, ("cassacao", "cassada", "cassar", "cassaram")),
    (CaseType.LICENSE_SUSPENSION, ("suspensao", "suspensa", "suspenso", "suspender")),
    (CaseType.POINTS_LIMIT, ("pontos", "pontuacao", "pontuei")),
    (CaseType.FINE_APPEAL, ("multa", "multado", "auto de infracao", "radar", "notificacao", "recurso")),
    (CaseType.OUT_OF_SCOPE, ("acidente", "batida", "indenizacao", "seguro")),
]

CONFIDENCE_THRESHOLD = 0.6

LLM_SYSTEM = (
    "You classify messages sent to a Brazilian traffic-law firm. "
    f"Allowed labels: {', '.join(c.value for c in CaseType)}. "
    'Reply with JSON only: {"case_type": "<label>"}'
)


def classify_rules(text: str) -> tuple[CaseType, float]:
    norm = normalize(text)
    hits = {case: sum(kw in norm for kw in kws) for case, kws in KEYWORDS}
    matched = [case for case, _ in KEYWORDS if hits[case] > 0]
    if not matched:
        return CaseType.UNKNOWN, 0.0
    top = matched[0]  # highest severity among matches
    confidence = min(0.95, 0.5 + 0.15 * hits[top])
    if len(matched) > 1 and top != CaseType.FINE_APPEAL:
        # Serious cases often mention "multa" too; that is expected, not ambiguity.
        others = [m for m in matched[1:] if m not in (CaseType.FINE_APPEAL, CaseType.POINTS_LIMIT)]
        if others:
            confidence -= 0.1
    return top, round(confidence, 2)


def classify(text: str, redacted_text: str, llm: LLM | None = None) -> tuple[CaseType, float, str]:
    case, confidence = classify_rules(text)
    if confidence >= CONFIDENCE_THRESHOLD or llm is None:
        return case, confidence, "rules"
    try:
        reply = json.loads(llm.complete(LLM_SYSTEM, redacted_text))  # only redacted text leaves
        label = CaseType(reply["case_type"])
    except Exception as exc:  # invalid JSON, unknown label, API error
        log.warning("LLM classification rejected, keeping rules result: %s", exc)
        return case, confidence, "rules"
    return label, CONFIDENCE_THRESHOLD, "llm"
