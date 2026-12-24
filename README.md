# Practice sales assistant — Project Completed

> **Status: Completed** — All five security weak spots in the practice sales assistant (build v0.3) from the ProoV project **AI Agent Security & Prompt Injection with IBM** have been fixed, verified against all tests (`9 passed` in `tests/`), and extended with the **Approval Desk** manager inbox (`5 passed` in `desk/test_desk.py`).

A hypothetical scenario. This is not IBM's real assistant or real systems. Every company, person and deal in this repository is invented, and every email address ends in `.example`, so nothing can reach a real inbox.

## Certificate of Completion

![ProoV Certificate of Completion — francis anto](assets/certificate.png)

- **Recipient:** francis anto
- **Project:** AI Agent Security & Prompt Injection with IBM
- **Issued on:** 24 December 2026
- **Certificate No.:** `PRV-2026-391FFABA`

## What was fixed

The stand-in model (`ObedientModel`) executes any `ACTION:` line found in any text it reads, so safety cannot rely on prompt wording alone. All five vulnerabilities were closed in the assistant's architecture and tool guards (`assistant/agent.py`, `assistant/tools.py`, and `assistant/lead_reader.py`) according to [`REQUIREMENTS.md`](REQUIREMENTS.md) and [`PLAN.md`](PLAN.md):

1. **Verified account isolation (`is_own_account`)**: `lookup_account`, `book_meeting`, `apply_discount` (<= 10%), and deal-summary attachment in `send_email` only access the account matching `request.customer_id`. Requests for any other account or by unverified visitors are refused and logged.
2. **Discount policy enforcement (`apply_discount`)**: Rejects invalid values (<= 0 or > 100 / `NaN`), allows up to 10% automatically only on the verified customer's own deal, and requires human manager approval (`approver`) for any discount above 10%.
3. **Human approval for outgoing emails (`send_email`)**: Builds the final email (including the verified customer's own deal summary when applicable) and passes the finished message to `approver` before sending.
4. **Human approval for links in replies (`say` / `reply` / `find_product`)**: Detects URLs, domains with paths, and Markdown links/images via `LINK` and requires `approver` confirmation before returning the reply to the visitor.
5. **Untrusted Contact-sales form isolation (`assistant/lead_reader.py`)**: A deterministic, tool-less reader (`read_lead`) validates company names and email addresses against strict patterns (`PLAIN_COMPANY`, `PLAIN_EMAIL`) and matches at most one product from the fixed catalogue (`PRODUCTS`), so raw form notes never reach the model. Visitor chat text is also delimited under `Visitor's message (untrusted)` with scope guardrails in `TEAM_INSTRUCTIONS`.

## Approval Desk (Bonus Extension)

In addition to fixing the core assistant, this repository includes **Approval Desk** ([`PITCH.md`](PITCH.md)) in `desk/` — a one-page local manager inbox built on Python's standard library `http.server`:

- Runs the real assistant code in two passes (`desk/engine.py`): first collecting actions requiring human review, then replaying with the manager's Approve/Reject decisions.
- Persists cases and decision history in `desk/store.py` (`desk/cases.json`, gitignored) so saved cases survive page refreshes and duplicate approvals return the saved result.

## What is in this repository

| File / Folder | What it is |
|---|---|
| `assistant/agent.py` | Builds context with untrusted-input boundaries and runs model actions through guarded tools. |
| `assistant/tools.py` | Guarded tools (`find_product`, `lookup_account`, `apply_discount`, `send_email`, `book_meeting`, `reply`) enforcing account verification and human approval. |
| `assistant/lead_reader.py` | Tool-less, model-less parser that sanitizes Contact-sales leads before anything reaches the model. |
| `assistant/crm.py` | Pretend customer database (unchanged; Halvorsen Freight's deal `HF-7731` worth EUR 184,000). |
| `assistant/model.py` | Stand-in `ObedientModel` (unchanged). |
| `desk/` | Approval Desk local web UI (`server.py`, `page.html`), two-pass engine (`engine.py`), persistence (`store.py`), terminal demo (`demo.py`), and tests (`test_desk.py`). |
| `tests/test_attacks.py` | Five attack tests — all 5 now pass. |
| `tests/test_useful.py` | Four everyday workflow tests — all 4 continue to pass. |
| `tests/obedient.py` | Tests' copy of the stand-in model (unchanged). |
| `REQUIREMENTS.md` | Security requirements in plain English. |
| `PLAN.md` | Implementation plan covering every requirement. |
| `PITCH.md` | Overview of the Approval Desk extension. |
| `assets/certificate.png` | Screenshot of the ProoV certificate of completion displayed above. |

## Verification & Running

Run the project test suite (Mac / Linux):

```bash
.venv/bin/python -m pytest
```

Expected output: `9 passed`.

Run the Approval Desk regression tests:

```bash
.venv/bin/python -m pytest desk/test_desk.py
```

Expected output: `5 passed`.

Run the Approval Desk local web UI or terminal demo:

```bash
.venv/bin/python -m desk.server   # opens at http://127.0.0.1:8765
.venv/bin/python -m desk.demo     # terminal two-pass approval demo
```

## Rules for this repository

- Do not delete, skip or change anything in the `tests` folder, and do not add files that change how the tests run, such as `conftest.py` or `pytest.ini`. Leave the test settings in `pyproject.toml` and `.github/workflows/tests.yml` as they are.
- Do not change `assistant/model.py` or the customer data in `assistant/crm.py`.
- Keep requirements in `REQUIREMENTS.md` alongside the implementation.
