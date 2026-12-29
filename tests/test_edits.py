"""The resume chat: proposed edits, applying them, and versions."""

import pytest
from fastapi.testclient import TestClient

from careerdesk.app import app
from careerdesk.profile.edits import AddBullet, EditError, MoveBullet, RemoveSkill, apply
from careerdesk.profile.store import load_profile
from careerdesk.profile.understand import understand

client = TestClient(app)


def test_the_chat_proposes_without_changing_anything():
    before = load_profile()
    reply = client.post("/api/profile/chat", json={"message": 'move "calendar sync" to top'}).json()
    assert reply["changes"] == ["Move the line containing “calendar sync” to the top of its job"]
    assert load_profile() == before


def test_an_edit_must_name_exactly_one_line():
    with pytest.raises(EditError, match="No line contains"):
        apply(load_profile(), [MoveBullet(find="Kubernetes migration")])
    with pytest.raises(EditError, match="lines contain"):
        apply(load_profile(), [MoveBullet(find="%")])  # in several lines


def test_a_failed_edit_leaves_the_profile_as_it_was():
    profile = load_profile()
    with pytest.raises(EditError):
        apply(profile, [AddBullet(company="Northwind", text="New line"), RemoveSkill(name="Rust")])
    assert profile == load_profile()


def test_the_chat_says_why_an_edit_cant_apply():
    reply = client.post("/api/profile/chat", json={"message": 'remove "never written anywhere"'}).json()
    assert reply["edits"] == [] and "No line contains" in reply["reply"]


def test_an_unknown_request_gets_the_help_text():
    assert understand("make it sound better").edits == []


def test_apply_saves_versions_and_restore_brings_one_back():
    first = client.get("/api/profile/history").json()
    assert [v["number"] for v in first] == [1]

    edit = understand("add skill GraphQL").edits
    saved = client.post("/api/profile/apply", json={"edits": [e.model_dump() for e in edit], "note": "Added GraphQL"}).json()
    assert saved["number"] == 2
    assert "GraphQL" in [s.name for s in load_profile().skills]

    restored = client.post("/api/profile/history/1/restore").json()
    assert restored["number"] == 3 and restored["note"] == "Restored version 1"
    assert "GraphQL" not in [s.name for s in load_profile().skills]
    assert [v["number"] for v in client.get("/api/profile/history").json()] == [3, 2, 1]


def test_an_old_version_can_be_viewed():
    client.get("/api/profile/history")
    assert client.get("/api/profile/history/1/ai").json()["track"] == "ai"
    assert client.get("/api/profile/history/9/ai").status_code == 404


def test_a_project_and_its_link_are_added_from_the_chat():
    from careerdesk.profile.understand import understand
    from careerdesk.profile.edits import apply
    profile = load_profile()
    added = understand("add project CareerDesk: AI job-search companion https://github.com/me/careerdesk").edits
    linked = understand("link CareerDesk: https://careerdesk.example/demo").edits
    after = apply(profile, [*added, *linked])
    project = next(p for p in after.projects if p.name == "CareerDesk")
    assert project.about == "AI job-search companion" and project.link == "https://careerdesk.example/demo"


def test_a_project_link_must_be_https():
    from careerdesk.profile.edits import AddProject, EditError, apply
    with pytest.raises(EditError, match="https://"):
        apply(load_profile(), [AddProject(name="X", about="An app", link="javascript:alert(1)")])
