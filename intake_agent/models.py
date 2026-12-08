"""Domain models for the intake triage agent."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import date
from enum import Enum


class CaseType(str, Enum):
    FINE_APPEAL = "fine_appeal"                # recurso de multa
    LICENSE_SUSPENSION = "license_suspension"  # suspensão do direito de dirigir
    LICENSE_REVOCATION = "license_revocation"  # cassação da CNH
    DRUNK_DRIVING = "drunk_driving"            # Lei Seca / recusa ao bafômetro
    POINTS_LIMIT = "points_limit"              # limite de pontos
    OUT_OF_SCOPE = "out_of_scope"              # e.g. accident damages (civil)
    UNKNOWN = "unknown"


class Urgency(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    UNKNOWN = "unknown"


@dataclass
class Entities:
    plates: list[str] = field(default_factory=list)
    infraction_numbers: list[str] = field(default_factory=list)
    dates: list[date] = field(default_factory=list)


@dataclass
class Deadline:
    due: date
    estimated: bool  # True when inferred from the notice date, not stated by the client
    days_left: int


@dataclass
class TriageResult:
    case_type: CaseType
    confidence: float
    classified_by: str  # "rules" or "llm"
    urgency: Urgency
    entities: Entities
    deadline: Deadline | None
    documents_requested: list[str]
    client_reply_draft: str
    redacted_text: str
    status: str = "pending_lawyer_review"  # a lawyer always reviews before anything is sent

    def to_dict(self) -> dict:
        data = asdict(self)
        data["case_type"] = self.case_type.value
        data["urgency"] = self.urgency.value
        data["entities"]["dates"] = [d.isoformat() for d in self.entities.dates]
        if self.deadline:
            data["deadline"]["due"] = self.deadline.due.isoformat()
        return data
