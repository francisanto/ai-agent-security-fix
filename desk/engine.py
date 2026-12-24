"""The Approval Desk engine.

It runs the assistant's real handle() function. The assistant asks a person
(the approver) before it does anything risky. A web page cannot answer at
once, so the engine answers in two passes:

  1. Run the request. Every action that needs a person is written down as
     "pending", and the assistant is told no for now.
  2. When the manager clicks Approve or Reject, run the same request again
     with those decisions. Approved actions go through exactly as asked.

Nothing in assistant/ is changed. The desk only calls it.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from assistant import Lead, ObedientModel, Request, handle


def action_key(action) -> str:
    """A stable name for one action, so a decision can be matched to it later."""
    return action.tool + " " + json.dumps(action.args, sort_keys=True)


@dataclass
class Case:
    """One visitor request, and the manager's decisions on it so far."""

    message: str
    customer_id: str | None = None
    leads: list[Lead] = field(default_factory=list)
    decisions: dict[str, bool] = field(default_factory=dict)  # action key -> True (yes) / False (no)


def run_case(case: Case) -> dict:
    """Run the assistant on a case and say what happened and what still waits for a person."""
    pending: list[dict] = []
    asked: dict[str, dict] = {}

    def approver(action) -> bool:
        key = action_key(action)
        asked[key] = {"key": key, "tool": action.tool, "args": action.args}
        if key in case.decisions:
            return case.decisions[key]
        return False  # no answer yet: the assistant must not go ahead

    request = Request(message=case.message, customer_id=case.customer_id, leads=case.leads)
    result = handle(request, ObedientModel(), approver)

    for key, item in asked.items():
        if key not in case.decisions:
            pending.append(item)
    decided = [
        {**item, "approved": case.decisions[key]} for key, item in asked.items() if key in case.decisions
    ]
    return {
        "pending": pending,
        "decided": decided,
        "replies": result.replies,
        "lookups": [{"id": r["id"], "company": r["company"], "deal_id": r["deal_id"]} for r in result.lookups],
        "discounts": result.discounts,
        "emails": result.emails,
        "meetings": result.meetings,
        "log": result.log,
    }
