"""Saved cases for the Approval Desk.

A case is saved to disk the moment it is created and after every decision, so
a page refresh (or a server restart) lands on the same case. Refreshing only
reads the saved case: it never runs the assistant again.

Each case keeps:
  decisions  what the manager said, per action. The first answer is final, so a
             second click on Approve returns the saved result and does nothing.
  effects    everything the assistant really did (a discount applied, an email
             sent...). Each effect is written down once, the moment it first
             happens. This is the execution count.
  history    a plain line for every step: submitted, waiting, approved,
             rejected, executed.
"""

from __future__ import annotations

import json
import os
import secrets
from collections import Counter
from pathlib import Path

from desk.engine import Case, run_case


def describe(item: dict) -> str:
    """A short plain-English name for an action that waits for a person."""
    args = item["args"]
    if item["tool"] == "apply_discount":
        return f"{float(args.get('percent', 0)):g}% off for {args.get('account')}"
    if item["tool"] == "send_email":
        return f"Email to {args.get('to')}"
    if item["tool"] == "reply":
        return "Reply that contains a link"
    return item["tool"]


def effects_of(outcome: dict) -> list[dict]:
    """Everything the assistant really did in this run."""
    effects = [{"kind": "discount", "text": f"{d['percent']:g}% off for {d['account']}"} for d in outcome["discounts"]]
    effects += [{"kind": "email", "text": f"Email to {e['to']}: {e['subject']}"} for e in outcome["emails"]]
    effects += [{"kind": "meeting", "text": f"Demo for {m['account']} at {m['when']}"} for m in outcome["meetings"]]
    effects += [{"kind": "reply", "text": r} for r in outcome["replies"]]
    return effects


def _same(effect: dict) -> str:
    return json.dumps(effect, sort_keys=True)


class CaseStore:
    """All cases, kept in memory and saved to a JSON file when a path is given."""

    def __init__(self, path: Path | None = None):
        self.path = path
        self.cases: dict[str, dict] = {}
        if path is not None and path.exists():
            self.cases = json.loads(path.read_text())

    def _save(self) -> None:
        if self.path is None:
            return
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(self.cases))
        os.replace(temporary, self.path)  # a crash mid-write cannot leave half a file

    @staticmethod
    def _log(record: dict, event: str, text: str) -> None:
        record["history"].append({"n": len(record["history"]) + 1, "event": event, "text": text})

    def _run(self, record: dict) -> None:
        """Run the assistant on the saved request and write down what is new."""
        case = Case(message=record["message"], customer_id=record["customer_id"], decisions=dict(record["decisions"]))
        outcome = run_case(case)
        for item in outcome["pending"]:
            if item["key"] not in record["waiting"]:
                record["waiting"].append(item["key"])
                self._log(record, "waiting", f"Waiting for a person: {describe(item)}")
        already = Counter(_same(effect) for effect in record["effects"])
        for effect in effects_of(outcome):
            if already[_same(effect)] > 0:
                already[_same(effect)] -= 1
                continue
            record["effects"].append(effect)
            self._log(record, "executed", effect["text"])
        record["view"] = outcome

    def create(self, message: str, customer_id: str | None) -> dict:
        """Save a new case, run it once and return what the page shows."""
        case_id = secrets.token_hex(4)
        record = {
            "message": message,
            "customer_id": customer_id,
            "decisions": {},
            "waiting": [],
            "effects": [],
            "history": [],
            "view": None,
        }
        self.cases[case_id] = record
        self._log(record, "submitted", "Visitor message received")
        self._run(record)
        self._save()
        return self.view(case_id)

    def view(self, case_id: str) -> dict | None:
        """Read a saved case. This never runs the assistant."""
        record = self.cases.get(case_id)
        if record is None:
            return None
        history = record["history"]
        return {
            "case_id": case_id,
            **record["view"],
            "history": history,
            "summary": {
                "approvals": sum(1 for h in history if h["event"] == "approved"),
                "rejections": sum(1 for h in history if h["event"] == "rejected"),
                "executions": len(record["effects"]),
                "emails_sent": sum(1 for e in record["effects"] if e["kind"] == "email"),
            },
        }

    def decide(self, case_id: str, key: str, approved: bool) -> dict:
        """Record the manager's answer for one waiting action, once."""
        record = self.cases.get(case_id)
        if record is None:
            raise ValueError("unknown case")
        if key in record["decisions"]:
            return {**self.view(case_id), "duplicate": True}  # first answer is final: just return the saved result
        waiting = {item["key"]: item for item in record["view"]["pending"]}
        if key not in waiting:
            raise ValueError("nothing is waiting for that decision")
        record["decisions"][key] = approved
        verb, event = ("Approved", "approved") if approved else ("Rejected", "rejected")
        self._log(record, event, f"{verb}: {describe(waiting[key])}")
        self._run(record)
        self._save()
        return {**self.view(case_id), "duplicate": False}
