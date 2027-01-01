"""The resume generator's step 2 (D43) with a stand-in Claude, on a copy of the sample profile: the title summary,
one-voice polish (checked), accepting a rewording and adding a point (both change your profile), and the saved
summary used when the resume is built."""

import pytest
from fastapi.testclient import TestClient

from careerdesk.app import app
from careerdesk.claude import client
from careerdesk.profile.store import load_profile
from careerdesk.resume.generator import _codes_choice, build

web = TestClient(app)


def answering(monkeypatch, answer):
    asked = {}

    def stand_in(feature, system, context, request, tool, max_tokens=1500):
        asked["request"] = request
        return answer
    monkeypatch.setattr(client, "ask", stand_in)
    return asked


def test_a_title_summary_is_checked_against_your_profile(monkeypatch):
    company = load_profile().jobs[0].company
    answering(monkeypatch, {"summary": f"Frontend engineer who builds product UI at {company}."})
    assert web.post("/api/builder/summary", json={"title": "Frontend Engineer", "lines": []}).json()["summary"].endswith(f"{company}.")
    answering(monkeypatch, {"summary": "Frontend engineer expert in Kubernetes."})  # not in your profile
    refused = web.post("/api/builder/summary", json={"title": "Frontend Engineer", "lines": []})
    assert refused.status_code == 422 and "Kubernetes" in refused.json()["detail"]


def test_polish_returns_only_checked_changes_and_marks_your_current_role(monkeypatch):
    profile = load_profile()
    current = next(b.text for j in profile.jobs if j.end is None for b in j.bullets)
    older = next(b.text for j in profile.jobs if j.end for b in j.bullets)
    asked = answering(monkeypatch, {"lines": [{"id": "l0", "text": "Lead " + current[:40]},
                                              {"id": "l1", "text": older + " using Kubernetes"}]})  # invents a tool
    got = web.post("/api/builder/polish", json={"lines": [current, older]}).json()
    assert [c["before"] for c in got["changes"]] == [current] and len(got["notes"]) == 1
    assert f"{current} [current]" in asked["request"]  # present tense for the role you hold now


def test_accepting_a_rewording_and_adding_a_point_change_your_profile():
    profile = load_profile()
    line = profile.jobs[0].bullets[0].text
    assert web.post("/api/builder/accept", json={"changes": [{"before": line, "after": "Lead the web platform team"}]}).status_code == 200
    texts = [b.text for b in load_profile().jobs[0].bullets]
    assert "Lead the web platform team" in texts and line not in texts
    added = web.post("/api/builder/point", json={"kind": "job", "index": 1, "text": "Mentored two new engineers",
                                                 "track": "frontend"})
    assert added.json() == {"text": "Mentored two new engineers"}
    assert "Mentored two new engineers" in [b.text for b in load_profile().jobs[1].bullets]
    assert web.post("/api/builder/point", json={"kind": "job", "index": 99, "text": "x y z", "track": "frontend"}).status_code == 404


def test_the_title_summary_is_saved_and_used_in_the_resume():
    profile = load_profile()
    choice = _codes_choice(profile, "Frontend Engineer", "frontend").model_copy(update={"summary": "My own words for this title."})
    assert build(profile, choice).summary == "My own words for this title."
    plain = _codes_choice(profile, "Frontend Engineer", "frontend")
    assert build(profile, plain).summary == profile.summaries["frontend"]  # none given: your track's summary


def test_without_claude_the_screen_is_told_why(monkeypatch):
    def off(*a, **k):
        raise client.Unavailable("Claude is off: add ANTHROPIC_API_KEY")
    monkeypatch.setattr(client, "ask", off)
    assert web.post("/api/builder/polish", json={"lines": ["Built a thing"]}).status_code == 503
