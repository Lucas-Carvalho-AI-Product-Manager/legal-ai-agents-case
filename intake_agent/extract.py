"""Entity extraction and deadline detection."""

from __future__ import annotations

import re
from datetime import date, timedelta

from .models import Deadline, Entities, Urgency
from .text import normalize

# Old format ABC-1234 and Mercosul format ABC1D23
PLATE_RE = re.compile(r"\b[A-Z]{3}-?\d[A-Z0-9]\d{2}\b")
INFRACTION_RE = re.compile(
    r"(?:\bAIT\b|auto de infra[cç][aã]o)\s*(?:n[º°o.]*)?\s*:?\s*([A-Z0-9][A-Z0-9-]{5,})",
    re.IGNORECASE,
)
DATE_RE = re.compile(r"\b(\d{2})/(\d{2})/(\d{4})\b")
DEADLINE_HINT_RE = re.compile(r"prazo[^0-9]{0,30}(\d{2}/\d{2}/\d{4})")


def _parse_date(text: str) -> date | None:
    m = DATE_RE.search(text)
    if not m:
        return None
    day, month, year = map(int, m.groups())
    try:
        return date(year, month, day)
    except ValueError:
        return None


def extract_entities(text: str) -> Entities:
    dates = []
    for m in DATE_RE.finditer(text):
        parsed = _parse_date(m.group(0))
        if parsed:
            dates.append(parsed)
    return Entities(
        plates=sorted(set(PLATE_RE.findall(text.upper()))),
        infraction_numbers=sorted({m.upper() for m in INFRACTION_RE.findall(text)}),
        dates=dates,
    )


def find_deadline(text: str, entities: Entities, today: date, default_days: int) -> Deadline | None:
    """Explicit deadline ("prazo até 20/12/2026") wins.

    Otherwise, estimate it from the earliest date mentioned (assumed to be the
    notice date) plus `default_days`. Estimated deadlines are flagged so the
    lawyer always confirms them against the official notice.
    """
    m = DEADLINE_HINT_RE.search(normalize(text))
    if m:
        due = _parse_date(m.group(1))
        if due:
            return Deadline(due=due, estimated=False, days_left=(due - today).days)
    if entities.dates:
        due = min(entities.dates) + timedelta(days=default_days)
        return Deadline(due=due, estimated=True, days_left=(due - today).days)
    return None


def urgency_for(deadline: Deadline | None) -> Urgency:
    if deadline is None:
        return Urgency.UNKNOWN
    if deadline.days_left <= 5:
        return Urgency.HIGH
    if deadline.days_left <= 15:
        return Urgency.MEDIUM
    return Urgency.LOW
