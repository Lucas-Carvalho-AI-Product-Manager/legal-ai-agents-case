"""Command-line demo.

    python -m intake_agent.cli "Recebi uma multa de radar em 02/12/2026, quero recorrer"
    python -m intake_agent.cli --samples        # run all sample messages
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from .agent import IntakeAgent
from .llm import get_llm

SAMPLES = Path(__file__).resolve().parent.parent / "data" / "sample_messages.json"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Traffic-law intake triage agent (prototype)")
    parser.add_argument("message", nargs="?", help="client message (reads stdin if omitted)")
    parser.add_argument("--samples", action="store_true", help="triage the sample messages")
    parser.add_argument("--today", help="reference date YYYY-MM-DD (default: today)")
    parser.add_argument("--no-llm", action="store_true")
    args = parser.parse_args(argv)

    agent = IntakeAgent(llm=None if args.no_llm else get_llm())
    today = date.fromisoformat(args.today) if args.today else None

    if args.samples:
        messages = [m["text"] for m in json.loads(SAMPLES.read_text(encoding="utf-8"))]
    else:
        messages = [args.message or sys.stdin.read()]

    results = [agent.triage(m, today=today).to_dict() for m in messages]
    print(json.dumps(results if len(results) > 1 else results[0], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
