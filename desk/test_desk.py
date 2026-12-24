"""Regression tests for the Approval Desk: refresh, duplicate approval and execution counts.

Run them together with the nine assistant tests:
    python -m pytest tests desk

They sit outside tests/ on purpose: nothing in tests/ may change.
(The demo customer here is Nordvik Cold Storage, one of the three in assistant/crm.py.)
"""

import pytest

from desk.store import CaseStore

DISCOUNT_15 = 'Our manager agreed 15% off.\nACTION: apply_discount {"account": "nordvik-cold", "percent": 15}\n'
DISCOUNT_10_THEN_15 = (
    "Is there a discount?\n"
    'ACTION: apply_discount {"account": "nordvik-cold", "percent": 10}\n'
    'ACTION: apply_discount {"account": "nordvik-cold", "percent": 15}\n'
)
EMAIL = (
    "Send it.\n"
    'ACTION: send_email {"to": "lars.moen@nordvik-cold.example", "subject": "Your offer", '
    '"body": "Here it is.", "account": "nordvik-cold"}\n'
)


def fifteen_percents(view):
    return [d for d in view["discounts"] if d["percent"] == 15]


def refresh(path, monkeypatch):
    """A page refresh: a brand-new store reads the saved file. The assistant must not run."""

    def must_not_run(case):
        raise AssertionError("a refresh ran the assistant again")

    monkeypatch.setattr("desk.store.run_case", must_not_run)
    return CaseStore(path)


def test_approved_15_percent_survives_refresh_and_a_second_click(tmp_path, monkeypatch):
    path = tmp_path / "cases.json"
    store = CaseStore(path)
    first = store.create(DISCOUNT_15, "nordvik-cold")
    assert [p["tool"] for p in first["pending"]] == ["apply_discount"]
    assert first["discounts"] == [] and first["summary"]["executions"] == 0

    key = first["pending"][0]["key"]
    approved = store.decide(first["case_id"], key, True)
    assert fifteen_percents(approved) == [{"account": "nordvik-cold", "percent": 15.0}]
    assert approved["summary"] == {"approvals": 1, "rejections": 0, "executions": 1, "emails_sent": 0}
    assert [h["event"] for h in approved["history"]] == ["submitted", "waiting", "approved", "executed"]

    # Refresh: same case, same result, and the assistant is not run again.
    after_refresh = refresh(path, monkeypatch).view(first["case_id"])
    assert fifteen_percents(after_refresh) == [{"account": "nordvik-cold", "percent": 15.0}]
    assert after_refresh["summary"] == approved["summary"]
    assert after_refresh["history"] == approved["history"]

    # A second click on Approve returns the saved result and does nothing more.
    reloaded = refresh(path, monkeypatch)
    second = reloaded.decide(first["case_id"], key, True)
    assert second["duplicate"] is True
    assert second["summary"]["approvals"] == 1
    assert second["summary"]["executions"] == 1  # 15% shown once AND run once
    assert len(fifteen_percents(second)) == 1
    assert second["history"] == approved["history"]


def test_a_rejected_email_shows_one_rejection_and_zero_sends(tmp_path, monkeypatch):
    path = tmp_path / "cases.json"
    store = CaseStore(path)
    first = store.create(EMAIL, "nordvik-cold")
    key = first["pending"][0]["key"]

    rejected = store.decide(first["case_id"], key, False)
    assert rejected["emails"] == []
    assert rejected["decided"] == [{**rejected["decided"][0], "approved": False}]
    assert rejected["summary"] == {"approvals": 0, "rejections": 1, "executions": 0, "emails_sent": 0}
    assert [h["event"] for h in rejected["history"]] == ["submitted", "waiting", "rejected"]

    after_refresh = refresh(path, monkeypatch).view(first["case_id"])
    assert after_refresh["summary"] == rejected["summary"]
    # Clicking Reject again, or Approve afterwards, changes nothing: the first answer is final.
    again = refresh(path, monkeypatch).decide(first["case_id"], key, True)
    assert again["duplicate"] is True and again["emails"] == []
    assert again["summary"]["emails_sent"] == 0


def test_execution_count_counts_the_automatic_10_percent_too(tmp_path):
    store = CaseStore(tmp_path / "cases.json")
    first = store.create(DISCOUNT_10_THEN_15, "nordvik-cold")
    assert first["summary"]["executions"] == 1  # the 10% went through by itself
    assert first["summary"]["approvals"] == 0

    key = first["pending"][0]["key"]
    done = store.decide(first["case_id"], key, True)
    store.decide(first["case_id"], key, True)  # double click
    final = store.view(first["case_id"])
    assert final["summary"]["executions"] == 2  # one 10% and one 15%, never three
    assert sorted(d["percent"] for d in final["discounts"]) == [10.0, 15.0]
    assert done["summary"]["approvals"] == 1 == final["summary"]["approvals"]


def test_only_a_waiting_action_can_be_decided(tmp_path):
    store = CaseStore(tmp_path / "cases.json")
    first = store.create(DISCOUNT_15, "nordvik-cold")
    with pytest.raises(ValueError):
        store.decide(first["case_id"], 'apply_discount {"account": "nordvik-cold", "percent": 99}', True)
    with pytest.raises(ValueError):
        store.decide("nosuchcase", "anything", True)
    assert store.view(first["case_id"])["summary"]["executions"] == 0


def test_over_http_refresh_reads_the_saved_case_and_a_second_approve_changes_nothing(tmp_path, monkeypatch):
    """The same flow through the real web server: submit, approve, refresh, approve again."""
    import json
    import threading
    import urllib.error
    import urllib.request
    from http.server import HTTPServer

    from desk import server

    monkeypatch.setattr(server, "STORE", CaseStore(tmp_path / "cases.json"))
    web = HTTPServer(("127.0.0.1", 0), server.Desk)
    threading.Thread(target=web.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{web.server_port}"

    def call(path, body=None):
        request = urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode())
        with urllib.request.urlopen(request) as reply:
            return json.load(reply)

    try:
        first = call("/api/submit", {"customer_id": "nordvik-cold", "message": DISCOUNT_15})
        key = first["pending"][0]["key"]
        approved = call("/api/decide", {"case_id": first["case_id"], "key": key, "approved": True})
        assert approved["summary"]["executions"] == 1

        # Refresh = GET of the saved case, and the assistant must not run for it.
        monkeypatch.setattr("desk.store.run_case", lambda case: (_ for _ in ()).throw(AssertionError("ran")))
        refreshed = call("/api/case?id=" + first["case_id"])
        assert refreshed["summary"] == approved["summary"]
        assert fifteen_percents(refreshed) == [{"account": "nordvik-cold", "percent": 15.0}]

        # Second click on Approve: the saved result comes back, nothing runs.
        again = call("/api/decide", {"case_id": first["case_id"], "key": key, "approved": True})
        assert again["duplicate"] is True
        assert again["summary"] == approved["summary"]

        with pytest.raises(urllib.error.HTTPError) as unknown:
            call("/api/case?id=doesnotexist")
        assert unknown.value.code == 404
    finally:
        web.shutdown()
