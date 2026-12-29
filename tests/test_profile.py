"""Module 1, profile: the summary and the resume versions, on the sample profile.

The tests always use the sample (conftest.py), never your private profile.
"""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from careerdesk.app import app
from careerdesk.profile.model import TRACKS
from careerdesk.profile.store import load_profile
from careerdesk.profile.versions import summary, version

client = TestClient(app)


def lines(profile_or_version) -> list[str]:
    """Every bullet in jobs and projects, as text."""
    return [b.text for item in [*profile_or_version.jobs, *profile_or_version.projects] for b in item.bullets]


@pytest.mark.parametrize("track", TRACKS)
def test_a_version_only_reorders_lines_already_in_the_profile(track):
    profile = load_profile()
    made = version(profile, track)
    assert set(lines(made)) <= set(lines(profile))  # nothing new is written
    assert made.summary == profile.summaries[track]
    assert sorted(made.skills) == sorted(s.name for s in profile.skills)  # every skill kept, none added


def test_a_version_puts_its_track_first():
    made = version(load_profile(), "frontend")
    northwind = made.jobs[0].bullets
    assert northwind[0].text.startswith("Rebuilt the booking flow")  # the frontend bullet moves up
    assert made.skills[:3] == ["React", "TypeScript", "CSS"]


def test_a_project_is_shown_only_when_it_speaks_to_the_track():
    assert [p.name for p in version(load_profile(), "ai").projects] == ["Recipe Finder"]
    assert version(load_profile(), "frontend").projects == []


def test_the_summary_adds_up_time_in_roles():
    at = summary(load_profile(), today=date(2026, 3, 1))
    assert at.years == 8  # 60 months at Northwind + 44 at Contoso = 104 months
    assert at.current == "Senior Software Engineer at Northwind"
    assert {t.track: t.evidence for t in at.tracks} == {"frontend": 3, "fullstack": 2, "ai": 2}


def test_the_routes_serve_the_summary_and_versions():
    assert client.get("/api/profile").json()["name"] == "Alex Rivera"
    assert client.get("/api/profile/versions/ai").json()["track_name"] == "AI product"
    assert client.get("/api/profile/versions/backend").status_code == 422  # not a track


def test_the_profile_page_gets_every_fact_as_cards():
    found = client.get("/api/profile/facts").json()
    profile = load_profile()
    assert found["name"] == profile.name and len(found["jobs"]) == len(profile.jobs)
    assert found["jobs"][0]["lines"][0]["text"] == profile.jobs[0].bullets[0].text
    assert all(any(ch.isdigit() for ch in a["text"]) for a in found["achievements"])  # measurable results only
    assert sorted(n for names in found["skills"].values() for n in names) == sorted(s.name for s in profile.skills)
