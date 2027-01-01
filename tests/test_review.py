"""The review agent: the queue, its steps, its bounds, and your connections. Nothing here reaches the internet."""

import pytest
from fastapi.testclient import TestClient

from careerdesk.app import app
from careerdesk.jobs.fetch import FetchError
from careerdesk.review import agent, connections, queue

client = TestClient(app)  # used without "with": the background agent isn't started in tests
CSV = """Notes:
"When exporting your connection data, you may notice that some of the email addresses are missing."

First Name,Last Name,URL,Email Address,Company,Position,Connected On
Priya,Shah,https://www.linkedin.com/in/priya,,"Stripe, Inc.",Engineering Manager,12 Mar 2021
Sam,Lee,https://www.linkedin.com/in/sam,sam@example.com,Acme,Staff Engineer,01 Jan 2020
"""
JOB = {"job_id": "brought-1", "company": "Stripe", "role": "Senior Frontend Engineer", "track": "frontend",
       "url": "", "description": "Senior Frontend Engineer\nWe use React and TypeScript to build our dashboard."}


@pytest.fixture(autouse=True)
def database(monkeypatch, tmp_path):
    monkeypatch.setenv("CAREERDESK_DB", str(tmp_path / "test.db"))
    monkeypatch.setattr(agent, "wake", lambda: None)
    monkeypatch.setattr(agent, "one_page", lambda profile, track, text, path, word=None, note="", propose=False, base=None: (
        path.parent.mkdir(parents=True, exist_ok=True), path.write_bytes(b"%PDF"),
        type("T", (), {"changes": ["moved"], "asked": ["React"], "gaps": [], "reworded": [], "worded_by": "code",
                       "fits": False, "fit_reason": "", "added": [], "new_skills": [], "wording": {}})())[2])


def test_connections_come_from_linkedins_export_and_match_by_company():
    people = connections.parse(CSV)
    assert [p.name for p in people] == ["Priya Shah", "Sam Lee"]
    connections.save(people)
    assert [p.name for p in connections.at("Stripe")] == ["Priya Shah"]  # "Stripe, Inc." is Stripe
    with pytest.raises(connections.BadFile):
        connections.parse("name,company\nA,B")


def test_a_job_is_queued_once_and_prepared_to_ready():
    connections.save(connections.parse(CSV))
    client.post("/api/review", json=JOB)
    client.post("/api/review", json=JOB)  # again: no second copy
    assert len(client.get("/api/review").json()) == 1

    assert agent.work_once()
    entry = client.get("/api/review").json()[0]
    assert entry["status"] == "waiting" and entry["changes"] == ["moved"] and entry["still_open"] is None  # Priya is there (D45)
    assert entry["known"] == 1 and entry["connections"] == [
        {"group": "Engineering managers", "people": [entry["connections"][0]["people"][0]]}]
    assert entry["connections"][0]["people"][0]["name"] == "Priya Shah"
    assert client.get("/api/review/brought-1/resume").content == b"%PDF"
    assert not agent.work_once()  # nothing left


def test_a_closed_posting_stops_at_the_first_step(monkeypatch):
    monkeypatch.setattr(agent, "still_open", lambda url: False)
    queue.add(queue.Job(**{**JOB, "url": "https://job-boards.greenhouse.io/stripe/jobs/1"}))
    agent.work_once()
    assert queue.get("brought-1").status == "closed"


def test_the_form_questions_are_read_for_a_job_board_form(monkeypatch):
    monkeypatch.setattr(agent, "still_open", lambda url: True)
    monkeypatch.setattr(agent, "form_questions", lambda url, answers: ["Why Stripe?"])
    queue.add(queue.Job(**{**JOB, "url": "https://job-boards.greenhouse.io/stripe/jobs/1"}))
    agent.work_once()
    assert queue.get("brought-1").questions == ["Why Stripe?"]


def test_a_failing_job_is_retried_then_needs_attention(monkeypatch):
    def broken(*args):
        raise FetchError("boards-api.greenhouse.io: timeout")

    monkeypatch.setattr(agent, "one_page", broken)
    queue.add(queue.Job(**JOB))
    for _ in range(queue.MAX_TRIES):
        agent.work_once()
    entry = queue.get("brought-1")
    assert entry.status == "attention" and entry.tries == queue.MAX_TRIES and "Tailoring" in entry.problem
    assert not agent.work_once()  # it isn't tried again on its own
    assert client.post("/api/review/brought-1/retry").json()["status"] == "queued"


def test_a_job_left_preparing_by_a_restart_goes_back_in_the_queue():
    entry = queue.add(queue.Job(**JOB))
    entry.status = "preparing"
    queue.save(entry)
    queue.resume_stuck()
    assert queue.get("brought-1").status == "queued"


def test_skip_takes_a_job_out_of_review():
    client.post("/api/review", json=JOB)
    client.delete("/api/review/brought-1")
    assert client.get("/api/review").json() == []


def test_connections_are_imported_through_the_route():
    assert client.post("/api/connections", json={"csv": CSV}).json() == {"imported": 2}
    assert client.get("/api/connections").json() == {"imported": 2}
    assert client.post("/api/connections", json={"csv": "not a csv"}).status_code == 400


def test_connections_are_grouped_by_role_most_useful_first():
    rows = "\n".join([
        "First Name,Last Name,URL,Email Address,Company,Position,Connected On",
        "A,One,u,,Stripe,Account Executive,1 Jan 2020", "B,Two,u,,Stripe,Senior Frontend Engineer,1 Jan 2020",
        "C,Three,u,,Stripe,Technical Recruiter,1 Jan 2020", "D,Four,u,,Stripe,Engineering Manager,1 Jan 2020",
        "E,Five,u,,Stripe,Backend Engineer,1 Jan 2020", "F,Six,u,,Stripe,Designer,1 Jan 2020"])
    connections.save(connections.parse(rows))
    groups = connections.grouped("Stripe", "frontend")
    assert [(g["group"], [p["name"] for p in g["people"]]) for g in groups] == [
        ("Recruiting", ["C Three"]), ("Engineering managers", ["D Four"]), ("Engineers in your track", ["B Two"]),
        ("Other engineers", ["E Five"]), ("Everyone else", ["A One", "F Six"])]


def test_a_new_import_shows_on_jobs_already_in_review():
    client.post("/api/review", json=JOB)
    assert client.get("/api/review").json()[0]["known"] == 0
    connections.save(connections.parse(CSV))
    assert client.get("/api/review").json()[0]["known"] == 1  # no Try again needed
