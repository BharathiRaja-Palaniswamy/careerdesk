"""Finding openings beyond the starter list: Adzuna, HN "Who is hiring?", discovery, company weight.
Nothing here reaches the internet."""

from datetime import date
from urllib.error import HTTPError

import pytest

from careerdesk.jobs import adzuna, store
from careerdesk.jobs.company import rank, weights
from careerdesk.jobs.discover import board_names, discover
from careerdesk.jobs.fetch import FetchError, get_json
from careerdesk.jobs.hn import boards
from careerdesk.jobs.model import Posting

TODAY = date(2026, 11, 22)


@pytest.fixture(autouse=True)
def database(monkeypatch, tmp_path):
    monkeypatch.setenv("CAREERDESK_DB", str(tmp_path / "test.db"))


def adzuna_result(id_, title, company, predicted="0"):
    return {"id": id_, "title": title, "company": {"display_name": company}, "location": {"display_name": "San Francisco, CA"},
            "redirect_url": f"https://www.adzuna.com/details/{id_}", "created": "2026-11-21T10:00:00Z",
            "description": "React and TypeScript", "salary_min": 180000, "salary_max": 220000, "salary_is_predicted": predicted}


def test_adzuna_is_not_searched_without_a_key(monkeypatch):
    monkeypatch.setattr(adzuna, "keys", lambda: ("", ""))
    assert adzuna.search(lambda url: pytest.fail("nothing should be asked")) == []


def test_adzuna_results_become_postings_and_estimated_pay_is_not_shown(monkeypatch):
    monkeypatch.setattr(adzuna, "keys", lambda: ("id", "key"))
    asked = []

    def get(url):
        asked.append(url)
        return {"results": [adzuna_result(1, "Senior Frontend Engineer", "Acme"), adzuna_result(2, "AI Engineer", "Beta", predicted="1")]}

    found = {p.key: p for p in adzuna.search(get)}
    assert len(asked) == len(adzuna.SEARCHES) and all(u.startswith("https://api.adzuna.com/") for u in asked)
    assert found["adzuna:1"].pay == "$180,000 – $220,000"
    assert found["adzuna:2"].pay == ""  # Adzuna's own estimate, not from the ad


def test_an_error_never_shows_the_address_with_the_key(monkeypatch):
    def refuse(request, timeout):
        raise HTTPError(request.full_url, 401, "Unauthorized", {}, None)

    monkeypatch.setattr("careerdesk.jobs.fetch._open", refuse)
    with pytest.raises(FetchError) as error:
        get_json("https://api.adzuna.com/v1/api/jobs/us/search/1?app_id=ID&app_key=SECRET")
    assert "SECRET" not in str(error.value) and str(error.value) == "api.adzuna.com: 401"


def test_hn_posts_give_company_boards():
    def get(url):
        if "search_by_date" in url:
            return {"hits": [{"objectID": "9", "title": "Ask HN: Who is hiring? (November 2026)"}]}
        return {"children": [
            {"text": "Acme (YC S24) | Frontend Engineer | SF | https:&#x2F;&#x2F;jobs.ashbyhq.com&#x2F;acme"},
            {"text": "Beta | Remote | <a href=\"https://boards.greenhouse.io/beta\">jobs</a>"},
            {"text": "Gamma | no board link, apply by email"}]}

    assert sorted(boards(get)) == [("Acme", "ashby", "acme"), ("Beta", "greenhouse", "beta")]


def test_board_names_from_a_company_name():
    assert board_names("Scale AI, Inc.") == ["scaleai", "scale-ai"]


def test_discovery_remembers_boards_and_misses(monkeypatch):
    def get(url):
        if "greenhouse.io/v1/boards/acme" in url:
            return {"jobs": [{"id": 1, "title": "Engineer", "location": {"name": "SF"}, "absolute_url": "https://x",
                              "first_published": "2026-11-20T00:00:00Z", "content": ""}]}
        raise FetchError("not found")

    added = discover([("Beta", "ashby", "beta")], ["Acme", "Nowhere Co"], get, "2026-11-22")
    assert added == 2
    assert {(c["name"], c["system"], c["board"]) for c in store.discovered()} == {("Beta", "ashby", "beta"), ("Acme", "greenhouse", "acme")}
    assert "nowhere co" in store.known_companies()["names"]  # a miss isn't tried again
    assert discover([], ["Nowhere Co"], lambda url: pytest.fail("not tried again"), "2026-11-23") == 0


def test_company_weight_rewards_momentum_ai_focus_and_hn():
    def role(n, title, track):
        return (Posting(key=f"k{n}", system="Ashby", company="Acme", title=title, location="SF", setup="", url="https://x",
                        posted="2026-11-20", description=""), track, "2026-11-20")

    kept = [role(1, "AI Engineer", "ai"), role(2, "AI Product Engineer", "ai"), role(3, "Frontend Engineer", "frontend")]
    weight = weights(kept, {"acme": "HN Who is hiring"}, TODAY)["acme"]
    assert weight.score == 50 + 6 + 10 + 5
    assert weight.why == ["3 roles of your kind posted in 30 days", "AI-focused", "On HN Who is hiring this month"]
    assert rank(90, 70) == 84


# Bounds: a refresh can't overlap, repeat at once, or make endless requests

def test_a_second_refresh_is_refused_while_one_runs_and_just_after(monkeypatch):
    from careerdesk.jobs import guard
    monkeypatch.setattr(guard, "_last_start", 0.0)
    guard.start()
    with pytest.raises(guard.Busy, match="already running"):
        guard.start()
    guard.finish()
    with pytest.raises(guard.Busy, match="moments ago"):
        guard.start()


def test_the_request_budget_stops_a_flood():
    from careerdesk.jobs.guard import Budget
    budget = Budget(lambda url: {}, 2)
    budget("a"), budget("b")
    with pytest.raises(FetchError, match="budget"):
        budget("c")


def test_remotive_keeps_us_roles_and_stops_after_four_fetches_a_day():
    from careerdesk.jobs import remotive
    board = {"jobs": [
        {"id": 1, "url": "https://remotive.com/remote-jobs/software-dev/a-1", "title": "Senior Frontend Engineer",
         "company_name": "Acme", "publication_date": "2026-11-21T10:00:00", "candidate_required_location": "USA",
         "salary": "$150k - $180k", "description": "<p>React</p>"},
        {"id": 2, "url": "https://remotive.com/x", "title": "Frontend Engineer", "company_name": "Euro",
         "publication_date": "2026-11-21T10:00:00", "candidate_required_location": "Europe only", "description": ""}]}
    found = remotive.jobs(lambda url: board, "2026-11-22")
    assert [(p.company, p.url, p.pay) for p in found] == [("Acme", "https://remotive.com/remote-jobs/software-dev/a-1", "$150k – $180k")]
    for _ in range(3):
        remotive.jobs(lambda url: board, "2026-11-22")
    assert remotive.jobs(lambda url: pytest.fail("a fifth fetch today"), "2026-11-22") is None


@pytest.mark.parametrize("where, ok", [("USA", True), ("USA, Canada", True), ("Americas", True), ("Worldwide", True),
                                      ("", True), ("Europe only", False), ("UK", False), ("LATAM", False)])
def test_remotive_roles_must_be_open_to_the_us(where, ok):
    from careerdesk.jobs.remotive import open_to_us
    assert open_to_us(where) == ok


def test_every_allowed_host_is_a_catalogued_free_source():
    from careerdesk.jobs.catalog import ALLOWED_HOSTS, SOURCES
    assert ALLOWED_HOSTS == {s.host for s in SOURCES}
    assert all(s.cost.startswith("Free") for s in SOURCES)


def test_a_discovered_board_that_is_gone_is_retired_and_not_rediscovered():
    discover([("Gone Co", "ashby", "goneco")], [], lambda url: {}, "2026-11-22")
    store.retire_company("ashby", "goneco")
    assert store.discovered() == []
    assert discover([("Gone Co", "ashby", "goneco")], [], lambda url: {}, "2026-11-23") == 0


@pytest.mark.parametrize("posted, board, name", [("Acme Robotics", "acme", "Acme Robotics"),
                                                ("Erica Holloway", "duranta", "Duranta"),
                                                ("", "charge-robotics", "Charge Robotics")])
def test_an_hn_company_is_named_by_its_board_when_the_post_says_otherwise(posted, board, name):
    from careerdesk.jobs.hn import name_for
    assert name_for(posted, board) == name
