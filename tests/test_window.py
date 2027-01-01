"""The Applications window (D39) on a made-up Jobs list: it fills itself up to 10, at most 2 per company and at
least 2 per track, the agent waits for Proceed, Ignore means Not interested, and a filled slot is refilled."""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from careerdesk.app import app
from careerdesk.apply import store as applications
from careerdesk.jobs import store as jobs_store
from careerdesk.jobs.model import Posting
from careerdesk.review import agent, queue, window

TODAY = date.today()
TITLES = {"frontend": "Senior Frontend Engineer", "fullstack": "Senior Full Stack Engineer", "ai": "Senior AI Engineer"}


def board(company: str, *tracks: str) -> None:
    """`company`'s board with one role per entry in `tracks` (the same track twice: two roles)."""
    found = [(Posting(key=f"ashby:{company}:{n}", system="Ashby", company=company, title=f"{TITLES[t]} {n}",
                      location="San Francisco, CA", setup="onsite", url=f"https://jobs.ashbyhq.com/{company}/{n}",
                      posted=TODAY.isoformat(), description="Building React, TypeScript and LLM product features."), t)
             for n, t in enumerate(tracks)]
    jobs_store.replace_company(company, found, TODAY.isoformat())


@pytest.fixture
def woken(monkeypatch):
    calls = []
    monkeypatch.setattr(agent, "wake", lambda: calls.append(1))
    return calls


@pytest.fixture
def many(woken):
    for n in range(8):  # each company: one card per track (similar roles fold under it, and stay out of the window)
        board(f"Front{n}", "frontend")
    for n in range(3):
        board(f"Full{n}", "fullstack")
        board(f"Brainy{n}", "ai")


def ups():
    return [e for e in queue.entries() if e.status == "upnext"]


def test_the_window_fills_to_10_with_at_most_2_per_company_and_2_per_track(many, woken):
    added = window.fill(TODAY)
    picked = ups()
    assert len(added) == window.CAP == len(picked)
    companies = [e.job.company for e in picked]
    assert max(companies.count(c) for c in companies) <= window.PER_COMPANY
    tracks = [e.job.track for e in picked]
    assert tracks.count("fullstack") >= 2 and tracks.count("ai") >= 2  # frontend leads the order, but not alone
    assert woken == [] and queue.next_queued() is None  # the agent waits for Proceed
    assert window.fill(TODAY) == []  # full: nothing more


def test_ignore_means_not_interested_and_the_slot_is_refilled(many):
    window.fill(TODAY)
    gone = ups()[0].job.job_id
    window.ignore(gone, TODAY)
    assert gone in jobs_store.dismissed() and queue.get(gone) is None
    refill = window.fill(TODAY)
    assert len(refill) == 1 and gone not in refill and len(ups()) == window.CAP


def test_proceed_starts_the_agent(many, woken):
    window.fill(TODAY)
    job_id = ups()[0].job.job_id
    assert window.proceed(job_id).status == "queued" and woken == [1] and queue.next_queued().job.job_id == job_id


def test_applying_counts_in_the_window_and_applied_frees_a_slot(many):
    window.fill(TODAY)
    entry = ups()[0]
    app = applications.create(entry.job.job_id, entry.job.company, entry.job.role, entry.job.track, entry.job.url)
    queue.remove(entry.job.job_id)  # what the board does once you've submitted
    assert window.fill(TODAY) == []  # still applying: counts as one of the 10
    applications.set_status(app.id, "applied")
    assert len(window.fill(TODAY)) == 1  # applied: out of the window, the next role comes in


def test_next_in_line_goes_in_even_past_10(many):
    window.fill(TODAY)
    extra = queue.Job(job_id="mine", company="Mine", role="Senior Frontend Engineer", track="frontend")
    assert window.next_in_line(extra).status == "upnext" and len(ups()) == window.CAP + 1


def test_the_board_fills_on_read_and_a_direct_ask_skips_up_next(many, woken):
    web = TestClient(app)
    statuses = [e["status"] for e in web.get("/api/review").json()]
    assert statuses.count("upnext") == window.CAP
    asked = web.post("/api/review", json={"job_id": "brought", "company": "Own", "role": "Staff Engineer", "track": "frontend"})
    assert asked.json()["status"] == "queued" and woken == [1]
    up = next(e for e in web.get("/api/review").json() if e["status"] == "upnext")["job"]["job_id"]
    assert web.post(f"/api/review/{up}/ignore").json() == {"ignored": up} and up in jobs_store.dismissed()
