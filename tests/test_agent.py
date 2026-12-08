import json
import unittest
from datetime import date

from intake_agent.agent import IntakeAgent
from intake_agent.classifier import classify_rules
from intake_agent.extract import extract_entities
from intake_agent.models import CaseType, Urgency
from intake_agent.text import redact

TODAY = date(2026, 12, 8)


class RecordingLLM:
    def __init__(self, reply):
        self.reply = reply
        self.prompts = []

    def complete(self, system, prompt):
        self.prompts.append(prompt)
        return self.reply


class RedactionTests(unittest.TestCase):
    def test_masks_cpf_phone_and_email(self):
        text = "CPF 123.456.789-09, tel (11) 98765-4321, email joao@exemplo.com"
        out = redact(text)
        self.assertNotIn("123.456.789-09", out)
        self.assertNotIn("98765-4321", out)
        self.assertNotIn("joao@exemplo.com", out)
        self.assertIn("[CPF]", out)
        self.assertIn("[TELEFONE]", out)
        self.assertIn("[EMAIL]", out)

    def test_dates_are_not_redacted(self):
        self.assertIn("01/12/2026", redact("notificação de 01/12/2026"))


class ClassifierTests(unittest.TestCase):
    def test_fine_appeal(self):
        self.assertEqual(classify_rules("Recebi uma multa de radar")[0], CaseType.FINE_APPEAL)

    def test_accents_are_ignored(self):
        self.assertEqual(classify_rules("SUSPENSÃO da minha CNH")[0], CaseType.LICENSE_SUSPENSION)

    def test_most_severe_case_wins(self):
        case, _ = classify_rules("Recebi multa da lei seca e recusei o bafômetro")
        self.assertEqual(case, CaseType.DRUNK_DRIVING)

    def test_unknown_when_no_keywords(self):
        self.assertEqual(classify_rules("Oi, tudo bem?"), (CaseType.UNKNOWN, 0.0))


class ExtractionTests(unittest.TestCase):
    def test_plates_old_and_mercosul(self):
        ents = extract_entities("placas abc-1234 e BRA2E19")
        self.assertEqual(ents.plates, ["ABC-1234", "BRA2E19"])

    def test_infraction_number(self):
        ents = extract_entities("auto de infração nº E12345678")
        self.assertEqual(ents.infraction_numbers, ["E12345678"])

    def test_invalid_date_ignored(self):
        self.assertEqual(extract_entities("em 31/02/2026").dates, [])


class AgentTests(unittest.TestCase):
    def test_explicit_deadline_is_high_urgency(self):
        r = IntakeAgent().triage("Lei seca: o prazo é até 10/12/2026", today=TODAY)
        self.assertFalse(r.deadline.estimated)
        self.assertEqual(r.deadline.days_left, 2)
        self.assertEqual(r.urgency, Urgency.HIGH)

    def test_estimated_deadline_is_flagged(self):
        r = IntakeAgent(default_deadline_days=15).triage("Multa, notificação chegou em 01/12/2026", today=TODAY)
        self.assertTrue(r.deadline.estimated)
        self.assertEqual(r.deadline.due, date(2026, 12, 16))

    def test_always_pending_lawyer_review(self):
        r = IntakeAgent().triage("Recebi uma multa", today=TODAY)
        self.assertEqual(r.status, "pending_lawyer_review")

    def test_reply_asks_for_documents(self):
        r = IntakeAgent().triage("Recebi uma multa", today=TODAY)
        self.assertIn("CNH", r.client_reply_draft)

    def test_llm_receives_only_redacted_text(self):
        llm = RecordingLLM(json.dumps({"case_type": "fine_appeal"}))
        r = IntakeAgent(llm=llm).triage("Preciso de ajuda, meu CPF é 123.456.789-09", today=TODAY)
        self.assertEqual(r.classified_by, "llm")
        self.assertNotIn("123.456.789-09", llm.prompts[0])

    def test_llm_invalid_label_rejected(self):
        llm = RecordingLLM(json.dumps({"case_type": "divorce"}))
        r = IntakeAgent(llm=llm).triage("Preciso de ajuda", today=TODAY)
        self.assertEqual(r.case_type, CaseType.UNKNOWN)
        self.assertEqual(r.classified_by, "rules")

    def test_llm_not_called_when_rules_confident(self):
        llm = RecordingLLM("{}")
        IntakeAgent(llm=llm).triage("Recebi uma multa de radar, quero fazer recurso", today=TODAY)
        self.assertEqual(llm.prompts, [])

    def test_to_dict_is_json_serializable(self):
        r = IntakeAgent().triage("Multa em 01/12/2026", today=TODAY)
        json.dumps(r.to_dict(), ensure_ascii=False)


if __name__ == "__main__":
    unittest.main()
