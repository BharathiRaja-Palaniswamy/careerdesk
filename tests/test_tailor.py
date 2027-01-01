"""Module 3, tailoring: chosen and ordered for a posting, never rewritten, one page, bounded."""

from fastapi.testclient import TestClient

from careerdesk.app import app
from careerdesk.profile.store import load_profile
from careerdesk.resume import onepage
from careerdesk.resume.choose import shorter, tailor
from careerdesk.resume.rules import KEEP, MAX_PAGE_TRIES

client = TestClient(app)
FRONTEND_POST = """Senior Frontend Engineer
Acme · San Francisco, CA
We build booking flows in React and TypeScript. You'll own the booking experience, booking performance
and accessibility, and work with design on our component library."""


def lines(item) -> set[str]:
    return {b.text for part in [*item.jobs, *item.projects] for b in part.bullets}


def test_tailoring_never_writes_a_line_that_isnt_yours():
    profile = load_profile()
    for track in ("frontend", "fullstack", "ai"):
        made = tailor(profile, track, FRONTEND_POST)
        assert lines(made.version) <= lines(profile)
        assert set(made.version.skills) <= {s.name for s in profile.skills}


def test_the_lines_the_posting_asks_about_lead_and_the_changes_say_so():
    made = tailor(load_profile(), "frontend", FRONTEND_POST)
    northwind = made.version.jobs[0].bullets
    assert northwind[0].text.startswith("Rebuilt the booking flow in React")  # React + booking, and a result
    assert made.version.skills[:3] == ["React", "TypeScript", "CSS"]
    assert made.asked[:2] == ["React", "TypeScript"]


def test_a_job_keeps_only_its_share_of_lines():
    made = tailor(load_profile(), "frontend", FRONTEND_POST, keep=(1, 1))
    assert [len(job.bullets) for job in made.version.jobs] == [1, 1]
    assert any("left out" in change for change in made.changes)


def test_shortening_always_ends():
    keep, steps = KEEP, 0
    while (keep := shorter(keep)) is not None:
        steps += 1
    assert steps < 20


def test_one_page_tries_shorter_versions_and_stops(monkeypatch, tmp_path):
    made_with = []
    monkeypatch.setattr(onepage, "make_pdf", lambda version, path: made_with.append([len(j.bullets) for j in version.jobs]))
    monkeypatch.setattr(onepage, "pages", lambda path: 2)  # never fits
    result = onepage.one_page(load_profile(), "frontend", FRONTEND_POST, tmp_path / "r.pdf")
    assert 1 < len(made_with) <= MAX_PAGE_TRIES  # bounded: it stops at MAX_PAGE_TRIES, or when it can't get shorter
    assert made_with[0] != made_with[-1]  # each try was shorter
    assert "over one page" in result.changes[-1]


def test_the_preview_route_reads_text_and_tailors():
    found = client.post("/api/tailor", json={"text": FRONTEND_POST}).json()
    assert found["job"]["company"] == "Acme" and found["tailored"]["version"]["skills"][0] == "React"
    assert client.post("/api/tailor", json={"text": "https://www.linkedin.com/jobs/view/1"}).status_code == 400


def test_apply_tailors_to_a_brought_post(monkeypatch, tmp_path):
    monkeypatch.setenv("CAREERDESK_DB", str(tmp_path / "test.db"))
    tailored = []
    monkeypatch.setattr("careerdesk.apply.routes.one_page",
                        lambda profile, track, text, path, base=None: (tailored.append(text), type("T", (), {"changes": ["moved"]})())[1])
    monkeypatch.setattr("careerdesk.apply.routes.open_and_fill", lambda *a: {"filled": [], "left": []})
    done = client.post("/api/apply", json={"job_id": "pasted-1", "company": "Acme", "role": "Senior Frontend Engineer",
                                           "track": "frontend", "url": "https://job-boards.greenhouse.io/acme/jobs/1",
                                           "description": FRONTEND_POST}).json()
    changes = done["application"]["changes"]
    assert tailored == [FRONTEND_POST] and changes[1:] == ["moved"]
    assert changes[0].startswith("No saved Frontend Engineer resume")  # which resume it started from (D32)
