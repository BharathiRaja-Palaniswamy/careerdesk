"""Waiting on connection (D45): a prepared job waits while you reach out, and is Ready 24 hours after you send;
with no connections there it's Ready at once; Apply now skips the wait."""

from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from careerdesk.app import app
from careerdesk.review import agent, connections, queue, reach

CSV = "First Name,Last Name,URL,Email Address,Company,Position,Connected On\nPriya,Shah,,,Acme,Engineering Manager,01 Jan 2026\n"
NOW = datetime(2027, 1, 1, 15, 5)


@pytest.fixture
def prepared(monkeypatch):
    """Prepare one job at `company` with a stand-in resume step."""
    monkeypatch.setattr(agent, "wake", lambda: None)
    monkeypatch.setattr(agent, "still_open", lambda url: None)

    def one_page(profile, track, text, path, word=None, note="", propose=False, base=None):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"%PDF")
        return type("T", (), {"changes": [], "asked": [], "gaps": [], "reworded": [], "worded_by": "code", "fits": False,
                              "fit_reason": "", "added": [], "new_skills": [], "wording": {}})()
    monkeypatch.setattr(agent, "one_page", one_page)

    def prepare(company):
        queue.add(queue.Job(job_id=f"{company}-1", company=company, role="Senior Frontend Engineer", track="frontend"))
        agent.work_once()
        return queue.get(f"{company}-1")
    return prepare


def test_with_a_connection_there_the_job_waits_and_without_one_it_is_ready(prepared):
    connections.save(connections.parse(CSV))
    waiting = prepared("Acme")
    assert waiting.status == "waiting" and waiting.resume_copy.endswith("_Resume.pdf")
    assert prepared("Globex").status == "ready"  # no one there: straight to Ready to apply


def test_the_job_is_ready_24_hours_after_you_send(prepared):
    connections.save(connections.parse(CSV))
    prepared("Acme")
    assert reach.release_due(NOW) == []  # not sent yet: it waits for you
    reach.sent("Acme-1", "Priya Shah", NOW)
    assert queue.get("Acme-1").reached_to == "Priya Shah"
    assert reach.release_due(NOW + timedelta(hours=23)) == []
    assert reach.release_due(NOW + timedelta(hours=24)) == ["Acme-1"] and queue.get("Acme-1").status == "ready"


def test_apply_now_skips_the_wait_and_only_a_waiting_job_can(prepared):
    connections.save(connections.parse(CSV))
    prepared("Acme")
    assert reach.apply_now("Acme-1").status == "ready"
    with pytest.raises(reach.Refused):
        reach.sent("Acme-1", "Priya", NOW)


def test_the_routes_record_the_message_and_skip_the_wait(prepared):
    connections.save(connections.parse(CSV))
    prepared("Acme")
    web = TestClient(app)
    assert web.post("/api/review/Acme-1/sent", json={"name": "Priya Shah"}).json()["reached_to"] == "Priya Shah"
    assert web.post("/api/review/Acme-1/apply-now").json()["status"] == "ready"
    assert web.post("/api/review/Acme-1/apply-now").status_code == 409  # not waiting any more
