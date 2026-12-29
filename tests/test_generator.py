"""The resume generator, step 1: points from your profile only, in your order, on a real PDF."""

import pytest
from fastapi.testclient import TestClient

from careerdesk.app import app
from careerdesk.resume.generator import BuildError, Choice, build, draft
from careerdesk.profile.store import load_profile

client = TestClient(app)


def test_a_title_gets_every_line_with_codes_choice_ticked_first():
    made = draft(load_profile(), "Frontend Engineer", "frontend")
    first = made.parts[0]
    assert len(first.lines) == len(load_profile().jobs[0].bullets)  # nothing from your profile is left out
    picked = [line.picked for line in first.lines]
    assert picked == sorted(picked, reverse=True) and any(picked)  # ticked ones come first


def test_product_engineer_is_a_title_on_the_full_stack_track():
    assert client.post("/api/builder/draft", json={"title": "Product Engineer"}).json()["track"] == "fullstack"
    assert client.post("/api/builder/draft", json={"title": "Design Engineer"}).status_code == 400  # say its kind
    assert client.post("/api/builder/draft", json={"title": "Design Engineer", "track": "frontend"}).status_code == 200


def test_the_resume_is_your_lines_in_your_order():
    profile = load_profile()
    lines = [b.text for b in profile.jobs[0].bullets][:3][::-1]  # three of them, reversed
    made = build(profile, Choice(title="AI Engineer", track="ai", skills=["React"],
                                 parts=[{"kind": "job", "index": 0, "lines": lines}]))
    assert made.title == "AI Engineer" and [b.text for b in made.jobs[0].bullets] == lines and made.skills == ["React"]


@pytest.mark.parametrize("parts, skills, reason", [
    ([{"kind": "job", "index": 0, "lines": ["Led a team of 400 engineers"]}], [], "Not a line of yours"),
    ([{"kind": "job", "index": 99, "lines": []}], [], "isn't in your profile"),
    ([{"kind": "job", "index": 0, "lines": []}], [], "at least one line"),
    ([], ["Rust"], "Not a skill"),
])
def test_anything_not_from_your_profile_is_refused(parts, skills, reason):
    with pytest.raises(BuildError, match=reason):
        build(load_profile(), Choice(title="AI Engineer", track="ai", skills=skills, parts=parts))


def test_a_resume_is_saved_per_title_previewed_downloaded_and_removed():
    profile = load_profile()
    line = profile.jobs[0].bullets[0].text
    choice = {"title": "AI Engineer", "track": "ai", "skills": ["React"], "parts": [{"kind": "job", "index": 0, "lines": [line]}]}
    kept = client.post("/api/builder/save", json=choice).json()
    assert kept["slug"] == "ai-engineer" and kept["pages"] == 1 and kept["stale"] is False
    assert [r["title"] for r in client.get("/api/resumes").json()] == ["AI Engineer"]
    shown = client.get("/api/resumes/ai-engineer/pdf")
    assert shown.content.startswith(b"%PDF") and shown.headers["content-disposition"].startswith("inline")
    assert client.get("/api/resumes/ai-engineer/pdf?download=true").headers["content-disposition"].startswith("attachment")
    reopened = client.post("/api/builder/draft", json={"title": "AI Engineer"}).json()  # what you kept is ticked again
    assert [l["text"] for l in reopened["parts"][0]["lines"] if l["picked"]] == [line] and reopened["chosen_skills"] == ["React"]
    client.delete("/api/resumes/ai-engineer")
    assert client.get("/api/resumes").json() == []


def test_a_resume_says_rebuild_when_your_profile_changed():
    from careerdesk.profile.edits import AddSkill, apply
    from careerdesk.profile.store import save_profile
    profile = load_profile()
    choice = {"title": "Frontend Engineer", "track": "frontend", "skills": [],
              "parts": [{"kind": "job", "index": 0, "lines": [profile.jobs[0].bullets[0].text]}]}
    client.post("/api/builder/save", json=choice)
    save_profile(apply(profile, [AddSkill(name="GraphQL")]))
    assert client.get("/api/resumes").json()[0]["stale"] is True
