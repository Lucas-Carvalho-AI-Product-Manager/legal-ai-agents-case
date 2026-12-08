# AI Intake Triage Agent for a Traffic-Law Firm

> Prototype inspired by a process discovery and AI-agents roadmap I led for a law firm specialized in traffic law.
> Client details are anonymized and all sample messages are fictional. This is not legal advice.

## The problem

Small traffic-law firms get most of their new cases through **WhatsApp**. Each first message ("I got a fine, can I appeal?") needs someone to:

1. understand what kind of case it is,
2. find the deadline, because missing it loses the case,
3. ask the client for the right documents,
4. route the case to a lawyer.

That work is repetitive and urgent, and it eats the lawyers' time. A message that sits unread for a day can cost the client their right to appeal.

## What the agent does

It turns a raw client message into a **structured, prioritized case card** for the lawyer, plus a **draft reply** to the client. The lawyer always reviews it before anything is sent.

```mermaid
flowchart LR
    A[WhatsApp message] --> B[Redact PII<br/>CPF, phone, email]
    B --> C[Classify case type<br/>rules first]
    C -- low confidence --> D[LLM fallback<br/>redacted text only,<br/>label must be valid]
    C --> E[Extract entities<br/>plate, infraction no., dates]
    D --> E
    E --> F[Deadline + urgency]
    F --> G[Document checklist<br/>+ draft reply]
    G --> H[(Case card<br/>pending lawyer review)]
```

**Example**

Input: `"Fui parado na lei seca e recusei o bafômetro. O prazo é até 10/12/2026. Meu CPF é 123.456.789-09."`

```json
{
  "case_type": "drunk_driving",
  "confidence": 0.8,
  "urgency": "high",
  "deadline": {"due": "2026-12-10", "estimated": false, "days_left": 2},
  "documents_requested": ["CNH (frente e verso)", "CRLV do veículo", "Auto de infração", "..."],
  "redacted_text": "... Meu CPF é [CPF].",
  "status": "pending_lawyer_review"
}
```

## Product and design decisions

| Decision | Why |
|---|---|
| **Human in the loop by design** | Every output has the status `pending_lawyer_review`. The agent prepares work, and the lawyer decides and signs. That is required for legal work. |
| **Rules first, LLM as fallback** | Most messages are easy to classify with keywords, which is cheap, fast and auditable. The LLM handles only ambiguous cases. |
| **Most severe case wins** | A Lei Seca message also mentions a "multa". The more serious type drives priority. |
| **PII redaction before any API call** | LGPD: CPF, phone and email never leave the firm's environment. |
| **LLM output is validated** | Only known labels are accepted. Anything else falls back to the rules result. |
| **Estimated deadlines are flagged** | When the client doesn't state a deadline, the agent estimates one from the notice date and marks it `estimated: true`, so the lawyer confirms it against the official notice. |

## Quick start

Requires Python 3.10+.

```bash
# Offline, no API key needed
python -m intake_agent.cli --samples --no-llm
python -m intake_agent.cli "Recebi uma multa de radar em 01/12/2026, quero recorrer"

# With Claude as the fallback classifier
pip install -r requirements.txt
export ANTHROPIC_API_KEY=your-key
python -m intake_agent.cli --samples
```

## Tests

```bash
python -m unittest discover -s tests -t .
```

There are 17 tests. They cover PII redaction, accent-insensitive classification, severity priority, plate formats (old and Mercosul), deadline logic, and checks that the LLM only sees redacted text and only returns valid labels.

## Metrics to track in a pilot

These are targets for a pilot, not measured results.

| Metric | Why it matters |
|---|---|
| Time from first message to triage | Core efficiency gain |
| % of cases whose deadline was flagged before it expired | Risk reduction, the main value for clients |
| Classification accuracy, sampled weekly against the lawyer's final label | Quality guardrail |
| Lawyer edits per draft reply | Trust and adoption signal |

## Roadmap

- WhatsApp Business API integration
- Read the notice from a photo (OCR + extraction)
- Next agents: appeal draft assistant and deadline monitor

## Project structure

```
intake_agent/
  text.py        # normalization + PII redaction
  classifier.py  # rules + LLM fallback with label validation
  extract.py     # plates, infraction numbers, dates, deadline, urgency
  agent.py       # pipeline, document checklist, draft reply
  llm.py         # Claude client + offline mock
  cli.py
data/sample_messages.json  # fictional messages
tests/
```

---
Built by [Lucas Carvalho](https://www.linkedin.com/in/lucas-carvalho888), AI Product Specialist.
