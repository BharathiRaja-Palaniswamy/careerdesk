"""Module 2, jobs: reading boards, your rules, the score, merging and the routes.
Boards are handed in as JSON here: no test reaches the internet."""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from careerdesk.app import app
from careerdesk.jobs import store
from careerdesk.jobs.fetch import FetchError, get_json
from careerdesk.jobs.listing import jobs
from careerdesk.jobs.model import Posting
from careerdesk.jobs.refresh import Company, refresh
from careerdesk.jobs.rules import hidden_reason, place, track
from careerdesk.jobs.sources import ashby, greenhouse, lever
from careerdesk.jobs.text import pay_range, plain
from careerdesk.profile.store import load_profile

TODAY = date(2026, 11, 22)
FRONTEND_TEXT = "We use React, TypeScript and CSS. Pay: $180,000 - $230,000. You'll build our front end in React."


def posting(title="Senior Frontend Engineer", location="Remote - US", setup="remote", description=FRONTEND_TEXT,
            posted="2026-11-20", company="Acme", key="greenhouse:acme:1", country=""):
    return Posting(key=key, system="Greenhouse", company=company, title=title, location=location, setup=setup,
                   country=country, url="https://example.com/job", posted=posted, description=description)


@pytest.fixture(autouse=True)
def database(monkeypatch, tmp_path):
    monkeypatch.setenv("CAREERDESK_DB", str(tmp_path / "test.db"))


# Reading boards

def test_each_board_becomes_one_posting_shape():
    gh = {"jobs": [{"id": 7, "title": "Senior Frontend Engineer", "location": {"name": "San Francisco, CA"},
                    "absolute_url": "https://job-boards.greenhouse.io/acme/jobs/7", "first_published": "2026-11-20T10:00:00-05:00",
                    "content": "&lt;p&gt;We use &lt;b&gt;React&lt;/b&gt;. $150K - $200K&lt;/p&gt;"}]}
    found = greenhouse("Acme", "acme", lambda url: gh)[0]
    assert (found.key, found.posted, found.description, found.pay) == ("greenhouse:acme:7", "2026-11-20", "We use React. $150K - $200K", "$150K – $200K")

    lv = [{"id": "x", "text": "Full Stack Engineer", "categories": {"allLocations": ["Remote, US"]}, "workplaceType": "remote",
           "country": "US", "hostedUrl": "https://jobs.lever.co/acme/x", "createdAt": 1795651200000, "descriptionPlain": "Node"}]
    assert lever("Acme", "acme", lambda url: lv)[0].setup == "remote"

    ab = {"jobs": [{"id": "y", "title": "AI Engineer", "location": "San Francisco", "isRemote": False, "workplaceType": "Hybrid",
                    "jobUrl": "https://jobs.ashbyhq.com/acme/y", "publishedAt": "2026-11-21T00:00:00Z", "descriptionPlain": "LLMs",
                    "isListed": True, "compensation": {"compensationTierSummary": "$200K – $250K"}},
                   {"id": "z", "title": "Hidden", "isListed": False}]}
    found = ashby("Acme", "acme", lambda url: ab)
    assert len(found) == 1 and found[0].pay == "$200K – $250K" and found[0].setup == "hybrid"


def test_only_allowed_job_boards_are_ever_asked():
    for url in ["https://evil.example.com/jobs", "http://api.lever.co/v0/postings/acme"]:
        with pytest.raises(FetchError, match="Not an allowed"):
            get_json(url)


def test_html_becomes_plain_text_and_pay_is_found():
    assert plain("&lt;script&gt;x&lt;/script&gt;&lt;p&gt;Hi&lt;/p&gt;").endswith("Hi")
    assert pay_range("Base pay $180K–$230K plus equity") == "$180K – $230K"
    assert pay_range("No numbers here") == ""


# Your rules

@pytest.mark.parametrize("title, expected", [
    ("Senior Frontend Engineer", "frontend"), ("Staff Full Stack Engineer", "fullstack"), ("AI Product Engineer", "ai"),
    ("Senior Backend Engineer", ""), ("Account Executive", ""), ("Sr. Counsel - Product, Engineering & AI", ""),
    ("iOS Engineer", ""),
    ("Forward Deployed Engineer", "fullstack"), ("Senior Forward-Deployed Software Engineer", "fullstack"),
    ("Forward Deployed AI Engineer", "ai"), ("Deployment Engineer", ""),
    ("Forward Deployed Engineer, Customer Solutions", "fullstack"), ("Frontend Developer, Mobile Web", "frontend"),
    ("Senior Backend Engineer, Payments", ""),
])
def test_your_kind_of_role(title, expected):
    assert track(posting(title=title)) == expected


@pytest.mark.parametrize("title", ["Senior Backend Software Engineer", "Staff Software Engineer, Infrastructure"])
def test_software_engineer_in_the_title_is_always_kept(title):
    assert track(posting(title=title, description="Kubernetes, Go and databases")) == "fullstack"


def test_a_plain_title_is_decided_by_its_description():
    assert track(posting(title="Software Engineer")) == "frontend"  # React, TypeScript, CSS, front end, React
    assert track(posting(title="Software Engineer", description="Kubernetes and databases")) == "fullstack"  # kept


@pytest.mark.parametrize("location, setup, country, expected", [
    ("Remote - US", "remote", "", "remote"),
    ("San Francisco, CA", "", "", "bay area"),
    ("Mountain View, CA - Hybrid", "hybrid", "", "bay area"),
    ("New York, NY", "", "", ""),
    ("Remote - Germany", "remote", "", ""),
    ("Remote; Denmark; Poland", "remote", "", ""),  # a bare "Remote" next to other countries
    ("Remote", "remote", "CA", ""),  # the board says Canada
])
def test_where_the_role_may_be(location, setup, country, expected):
    assert place(posting(location=location, setup=setup, country=country)) == expected


@pytest.mark.parametrize("change, reason", [
    ({"location": "New York, NY", "setup": ""}, "Location"),
    ({"description": "You must be authorized to work in the US without sponsorship."}, "can't sponsor"),
    ({"title": "Engineering Manager, Frontend"}, "manager"),
    ({"title": "Frontend Engineer II"}, "Below senior"),
    ({"title": "Software Engineer, Early Career (AI)"}, "Below senior"),
    ({"title": "Senior Machine Learning Engineer, Ads Ranking"}, "modeling"),
    ({"posted": "2026-10-20"}, "Posted more than 30 days"),
])
def test_a_rule_hides_a_role_with_the_reason(change, reason):
    assert reason in hidden_reason(posting(**change), TODAY, needs_sponsorship=True)


def test_the_sponsorship_rule_applies_only_when_your_profile_needs_sponsorship():
    says_no = posting(description="You must be authorized to work in the US without sponsorship.")
    assert "can't sponsor" in hidden_reason(says_no, TODAY, needs_sponsorship=True)
    assert hidden_reason(says_no, TODAY, needs_sponsorship=False) == ""


def test_a_role_that_passes_every_rule_has_no_reason():
    assert hidden_reason(posting(), TODAY, needs_sponsorship=True) == ""
    assert hidden_reason(posting(title="Senior ML Engineer, LLM Agents"), TODAY, needs_sponsorship=True) == ""  # product AI stays


# Score, merging, folding

def test_the_score_explains_itself():
    card = jobs([(posting(), "frontend", "2026-11-20")], load_profile(), TODAY)[0]
    assert card.score >= 80 and card.fit == "strong"
    assert card.why[0] == "The title fits your Frontend track"
    assert any("React" in w for w in card.why)


def test_a_missing_technology_is_a_gap_and_go_the_word_is_not():
    text = FRONTEND_TEXT + " Our services are in Rust. Let's go build."
    card = jobs([(posting(description=text), "frontend", "2026-11-20")], load_profile(), TODAY)[0]
    assert card.gaps == ["Asks for Rust"]


def test_the_same_role_posted_twice_is_one_card():
    two = [(posting(key="greenhouse:acme:1", location="San Francisco, CA", setup="", posted="2026-11-18"), "frontend", "2026-11-18"),
           (posting(key="greenhouse:acme:2", title="Sr. Frontend Engineer", location="Remote - US"), "frontend", "2026-11-20")]
    cards = jobs(two, load_profile(), TODAY)
    assert len(cards) == 1
    assert cards[0].location == "Remote - US; San Francisco, CA" and cards[0].setup == "remote"


def test_the_same_role_posted_once_per_city_is_one_card():
    cities = ["Aarhus, Denmark", "Albuquerque, NM, USA", "Remote - US"]
    copies = [(posting(key=f"ashby:acme:{n}", title=f"Senior Software Engineer, AI Data - {city}", location="Remote"),
               "ai", "2026-11-20") for n, city in enumerate(cities)]
    copies.append((posting(key="ashby:acme:9", title="Senior Software Engineer, AI Data - Payments", location="Remote"),
                   "ai", "2026-11-20"))
    titles = sorted(c.role for c in jobs(copies, load_profile(), TODAY))
    assert len(titles) == 2 and titles[1].endswith("- Payments")  # a team name isn't a place: its own role


def test_similar_roles_at_one_company_fold_under_the_best():
    two = [(posting(key="a"), "frontend", "2026-11-20"),
           (posting(key="b", title="Senior Frontend Engineer, Checkout", description="React"), "frontend", "2026-11-20")]
    cards = {c.id: c for c in jobs(two, load_profile(), TODAY)}
    assert cards["a"].similar == 1 and not cards["a"].folded
    assert cards["b"].folded


# Refresh and routes

def test_a_refresh_keeps_your_roles_and_reports_a_failed_board(monkeypatch):
    monkeypatch.setattr("careerdesk.jobs.refresh.companies", lambda: [
        Company(name="Acme", system="greenhouse", board="acme"), Company(name="Gone", system="lever", board="gone")])
    board = {"jobs": [
        {"id": 1, "title": "Senior Frontend Engineer", "location": {"name": "Remote - US"}, "absolute_url": "https://x/1",
         "first_published": "2026-11-20T00:00:00Z", "content": FRONTEND_TEXT},
        {"id": 2, "title": "Account Executive", "location": {"name": "Remote - US"}, "absolute_url": "https://x/2",
         "first_published": "2026-11-20T00:00:00Z", "content": "Sell"}]}

    def get(url):
        if "lever" in url:
            raise FetchError("api.lever.co: 404")
        if "algolia" in url:
            return {"hits": []}  # no HN thread this month
        if "remotive" in url:
            return {"jobs": []}
        return board

    report = refresh(get, TODAY)
    assert (report["companies"], report["read"], report["kept"]) == (1, 2, 1)
    assert report["failed"] == ["Gone: api.lever.co: 404"]
    assert [p.title for p, _, _ in store.postings()] == ["Senior Frontend Engineer"]


def test_the_jobs_route_lists_cards():
    store.replace_company("Acme", [(posting(), "frontend")], "2026-11-20")
    found = TestClient(app).get("/api/jobs").json()
    assert found["jobs"][0]["role"] == "Senior Frontend Engineer" and found["refresh"] is None


@pytest.mark.parametrize("title", ["Senior ASIC Package Design Engineer", "RTL Design Engineer, Networking / NoC"])
def test_hardware_design_roles_are_not_frontend(title):
    assert track(posting(title=title)) == ""


def test_a_job_found_in_the_last_two_days_is_new():
    old = (posting(key="a", title="Senior Frontend Engineer"), "frontend", "2026-11-15")
    fresh = (posting(key="b", title="Senior Full Stack Engineer", company="Beta"), "fullstack", "2026-11-21")
    cards = {c.id: c for c in jobs([old, fresh], load_profile(), TODAY)}
    assert not cards["a"].new and cards["b"].new and cards["b"].first_seen == "2026-11-21"


def test_not_interested_is_saved_and_stays_hidden():
    client = TestClient(app)
    store.replace_company("Acme", [(posting(), "frontend")], "2026-11-20")
    client.post("/api/jobs/not-interested", json={"job_id": "greenhouse:acme:1"})
    store.replace_company("Acme", [(posting(), "frontend")], "2026-11-21")  # a refresh reads it again
    assert client.get("/api/jobs").json()["jobs"][0]["dismissed"]


def test_the_jobs_order_is_trending_then_starred_then_frontend_then_newest_then_fit():
    from careerdesk.jobs.listing import Job
    from careerdesk.jobs.order import ordered

    def card(id, company="Acme", track="fullstack", days=1, score=80, trending=False):
        return Job(id=id, company=company, role="r", track=track, level="senior", location="", setup="", posted_days=days,
                   seen_on=[], fit="strong", score=score, pay="", why=[], gaps=[], url="", trending=trending)
    cards = [card("old-fe", track="frontend", days=5), card("fs"), card("star", company="Starry", days=9),
             card("hot", days=30, score=60, trending=True), card("new-fe", track="frontend", days=0, score=70),
             card("new-fe-better", track="frontend", days=0, score=90)]
    assert [c.id for c in ordered(cards, starred={"starry"})] == ["hot", "star", "new-fe-better", "new-fe", "old-fe", "fs"]



def test_a_role_up_to_30_days_old_counts_and_the_newest_at_a_company_is_the_card():
    assert hidden_reason(posting(posted="2026-11-02"), TODAY, needs_sponsorship=True) == ""  # 20 days old: kept (D44)
    older = posting(key="old", title="Senior Frontend Engineer, Checkout", posted="2026-11-05", description=FRONTEND_TEXT + " Rust")
    newer = posting(key="new", title="Senior Frontend Engineer, Growth", posted="2026-11-20")
    cards = {c.id: c for c in jobs([(older, "frontend", "2026-11-05"), (newer, "frontend", "2026-11-20")], load_profile(), TODAY)}
    assert not cards["new"].folded and cards["new"].similar == 1 and cards["old"].folded  # newest leads, whatever its fit
