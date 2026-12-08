"""Intake triage agent: turns a client's first WhatsApp message into a
structured, prioritized case card for the lawyer.

Pipeline: redact -> classify -> extract -> deadline/urgency -> checklist
-> draft reply. Output status is always `pending_lawyer_review`:
the agent prepares work, the lawyer decides.
"""

from __future__ import annotations

from datetime import date

from .classifier import classify
from .extract import extract_entities, find_deadline, urgency_for
from .llm import LLM
from .models import CaseType, TriageResult, Urgency
from .text import redact

BASE_DOCS = ["CNH (frente e verso)", "CRLV do veículo"]

DOCUMENTS: dict[CaseType, list[str]] = {
    CaseType.FINE_APPEAL: BASE_DOCS + ["Notificação de autuação ou de penalidade"],
    CaseType.LICENSE_SUSPENSION: BASE_DOCS + ["Notificação de instauração do processo de suspensão"],
    CaseType.LICENSE_REVOCATION: BASE_DOCS + ["Notificação do processo de cassação"],
    CaseType.DRUNK_DRIVING: BASE_DOCS + ["Auto de infração", "Notificações recebidas após a abordagem"],
    CaseType.POINTS_LIMIT: BASE_DOCS + ["Extrato de pontuação da CNH"],
}

CASE_LABELS_PT = {
    CaseType.FINE_APPEAL: "recurso de multa",
    CaseType.LICENSE_SUSPENSION: "suspensão do direito de dirigir",
    CaseType.LICENSE_REVOCATION: "cassação da CNH",
    CaseType.DRUNK_DRIVING: "infração da Lei Seca",
    CaseType.POINTS_LIMIT: "limite de pontos na CNH",
}


def draft_reply(case: CaseType, docs: list[str], urgency: Urgency) -> str:
    if case == CaseType.OUT_OF_SCOPE:
        return (
            "Olá! Obrigado pelo contato. Pelo que você descreveu, o caso pode envolver outra área do direito. "
            "Um advogado da nossa equipe vai analisar e te orientar sobre o melhor caminho."
        )
    if case == CaseType.UNKNOWN:
        return (
            "Olá! Obrigado pelo contato. Para entendermos melhor, você pode nos contar o que aconteceu "
            "e enviar uma foto da notificação que recebeu?"
        )
    lines = [
        f"Olá! Recebemos sua mensagem sobre {CASE_LABELS_PT[case]}.",
        "Para o advogado analisar o seu caso, envie por aqui:",
        *[f"- {d}" for d in docs],
    ]
    if urgency == Urgency.HIGH:
        lines.append("Seu caso parece ter prazo próximo, por isso vamos priorizar a análise.")
    return "\n".join(lines)


class IntakeAgent:
    def __init__(self, llm: LLM | None = None, default_deadline_days: int = 15) -> None:
        self.llm = llm
        # Placeholder for estimating a deadline from the notice date. The real
        # deadline is the one printed on the notice: the lawyer must confirm it.
        self.default_deadline_days = default_deadline_days

    def triage(self, message: str, today: date | None = None) -> TriageResult:
        today = today or date.today()
        redacted = redact(message)
        case, confidence, source = classify(message, redacted, self.llm)
        entities = extract_entities(message)
        deadline = find_deadline(message, entities, today, self.default_deadline_days)
        urgency = urgency_for(deadline)
        docs = DOCUMENTS.get(case, [])
        return TriageResult(
            case_type=case,
            confidence=confidence,
            classified_by=source,
            urgency=urgency,
            entities=entities,
            deadline=deadline,
            documents_requested=docs,
            client_reply_draft=draft_reply(case, docs, urgency),
            redacted_text=redacted,
        )
