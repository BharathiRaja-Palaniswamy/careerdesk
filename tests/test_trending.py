"""Trending against a stand-in Tavily, a stand-in Claude and stand-in job boards: what is sent, which source each
company's roles come from (never a job site), how it feeds the Jobs list, and that LinkedIn is never searched. No real request is made (conftest blocks Tavily, Claude has no key)."""

import io
import json
import urllib.error

import pytest

from careerdesk.claude import client
from careerdesk.profile.store import load_profile
from datetime import date

from careerdesk.jobs.fetch import FetchError
from careerdesk.jobs.model import Posting
from careerdesk.jobs import discover
from careerdesk.jobs import store as jobs_store
from careerdesk.jobs.listing import jobs
from careerdesk.trending import careers, feed, labels, page_roles, pick, sources, store, tavily


class StandInTavily:
    """Answers each search with `results(body)`; keeps every request's body and headers."""

    def __init__(self, results=lambda body: [], status=None):
        self.results, self.status, self.sent = results, status, []

    def __call__(self, request, timeout=None):
        body = json.loads(request.data)
        self.sent.append({"url": request.full_url, "method": request.get_method(), "body": body,
                          "auth": request.get_header("Authorization")})
        if self.status:
            raise urllib.error.HTTPError(request.full_url, self.status, "no", {}, None)
        return io.BytesIO(json.dumps({"results": self.results(body)}).encode())


def result(n, url=None):
    return {"title": f"Story {n}", "url": url or f"https://techcrunch.com/{n}", "content": f"Acme{n} raised money",
            "published_date": "Mon, 28 Dec 2026 10:00:00 GMT"}


@pytest.fixture
def keyed(monkeypatch):
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-test")


def test_a_search_posts_to_tavily_excludes_linkedin_and_drops_its_links(keyed, monkeypatch):
    stand_in = StandInTavily(lambda body: [result(1), result(2, "https://www.linkedin.com/posts/x"),
                                           result(3, "http://plain.example.com/a")])
    monkeypatch.setattr(tavily, "_open", stand_in)
    found = tavily.search("startups", topic="news", exclude_domains=["example.org"])
    sent = stand_in.sent[0]
    assert sent["url"] == "https://api.tavily.com/search" and sent["method"] == "POST"
    assert sent["auth"] == "Bearer tvly-test" and sent["body"]["search_depth"] == "basic"
    assert set(tavily.NEVER) <= set(sent["body"]["exclude_domains"]) and "example.org" in sent["body"]["exclude_domains"]
    assert [r.url for r in found] == ["https://techcrunch.com/1"]  # LinkedIn and plain http dropped


def test_without_a_key_nothing_is_sent(monkeypatch):
    stand_in = StandInTavily()
    monkeypatch.setattr(tavily, "_open", stand_in)
    with pytest.raises(tavily.Unavailable, match="TAVILY_API_KEY"):
        tavily.search("x")
    assert stand_in.sent == []


def test_tavilys_limits_are_said_plainly_without_the_key(keyed, monkeypatch):
    monkeypatch.setattr(tavily, "_open", StandInTavily(status=432))
    with pytest.raises(tavily.Unavailable, match="credits are used up") as raised:
        tavily.search("x")
    assert "tvly-test" not in str(raised.value)


def test_claude_sees_only_targets_and_its_picks_are_checked(monkeypatch):
    asked = {}

    def stand_in_ask(feature, system, context, request, tool, max_tokens=1500):
        asked.update(context=context, request=request)
        return {"companies": [
            {"name": "Acme1", "why": "Raised a Series A.", "public": False, "ticker": "", "sources": [1]},
            {"name": "acme1", "why": "again", "public": False, "ticker": "", "sources": [1]},  # duplicate
            {"name": "Ghost", "why": "made up", "public": False, "ticker": "", "sources": [9]},  # cites nothing given
            {"name": "BigCo", "why": "Listed.", "public": True, "ticker": "not a ticker", "sources": [2]},
            {"name": "Listed Inc", "why": "Listed.", "public": True, "ticker": "lst", "sources": [2]}]}

    monkeypatch.setattr(client, "ask", stand_in_ask)
    profile = load_profile()
    picks = pick.pick([tavily.Result(title="S1", url="https://a.com/1", snippet="x"),
                       tavily.Result(title="S2", url="https://a.com/2", snippet="y")], profile)
    assert [p.name for p in picks] == ["Acme1", "BigCo", "Listed Inc"]
    assert picks[1].public is False and picks[1].ticker == ""  # a ticker that doesn't look like one isn't kept
    assert picks[2].ticker == "LST" and picks[0].sources[0].url == "https://a.com/1"
    assert profile.name not in asked["context"] and profile.email not in asked["context"]
    assert "Forward Deployed Engineer" in asked["context"] and "[1] S1" in asked["request"]


def posting(title, location="San Francisco, CA", company="Acme", posted=None):
    return Posting(key=f"ashby:{company.lower()}:{title}", system="Ashby", company=company, title=title, location=location,
                   setup="onsite", url="https://jobs.ashbyhq.com/acme/1", posted=posted or date.today().isoformat(),
                   description="Senior role building React and TypeScript product UI.")


def a_pick(name):
    return pick.Pick(name=name, group=pick.GROUPS[0], focus="Tools", why=f"{name} raised money.", public=False, ticker="",
                     sources=[pick.Link(title="Story", url="https://techcrunch.com/1")])


def test_board_links_are_recognized():
    assert careers.board_link("Apply at https://jobs.ashbyhq.com/acme-ai/123") == ("ashby", "acme-ai")
    assert careers.board_link("[Jobs](https://job-boards.greenhouse.io/acme)") == ("greenhouse", "acme")
    assert careers.board_link("https://jobs.lever.co/acme") == ("lever", "acme")
    assert careers.board_link("https://acme.com/careers") is None


def test_the_careers_page_is_the_companys_own_never_a_job_site(keyed, monkeypatch):
    stand_in = StandInTavily(lambda body: [result(1, "https://www.ycombinator.com/companies/acme/jobs"),
                                           result(2, "https://acme.com/blog/hello"), result(3, "https://acme.com/careers")])
    monkeypatch.setattr(tavily, "_open", stand_in)
    assert careers.find_page("Acme") == "https://acme.com/careers"
    assert "builtinsf.com" in stand_in.sent[0]["body"]["exclude_domains"]


def test_extract_reads_pages_in_one_request_and_never_linkedin(keyed, monkeypatch):
    sent = []

    def stand_in(request, timeout=None):
        sent.append(json.loads(request.data))
        return io.BytesIO(json.dumps({"results": [{"url": "https://acme.com/careers", "raw_content": "Jobs"}],
                                      "failed_results": []}).encode())
    monkeypatch.setattr(tavily, "_open", stand_in)
    assert tavily.extract(["https://acme.com/careers", "https://www.linkedin.com/company/acme/jobs"]) == {
        "https://acme.com/careers": "Jobs"}
    assert sent[0]["urls"] == ["https://acme.com/careers"] and sent[0]["extract_depth"] == "basic"


def test_roles_claude_reads_on_a_page_must_be_on_the_page(monkeypatch):
    page = "Open roles\n- [Senior Frontend Engineer](https://acme.com/jobs/1) San Francisco, CA\n- Designer"
    monkeypatch.setattr(client, "ask", lambda *a, **k: {"pages": [{"company": "Acme", "roles": [
        {"title": "Senior Frontend Engineer", "location": "San Francisco, CA", "link": "https://acme.com/jobs/1"},
        {"title": "Staff AI Engineer", "location": "San Francisco, CA", "link": ""},  # not on the page
        {"title": "Designer", "location": "", "link": "https://evil.example.com/x"}]}]})
    found = page_roles.roles_on_pages({"Acme": ("https://acme.com/careers", page)})["Acme"]
    assert [p.title for p in found] == ["Senior Frontend Engineer", "Designer"]
    assert found[0].url == "https://acme.com/jobs/1" and found[1].url == "https://acme.com/careers"  # link not on page
    assert found[0].system == "Careers page"


def test_each_company_gets_its_own_source_board_then_careers_page(keyed, monkeypatch):
    boards = {"acme": [posting("Senior Frontend Engineer")]}
    monkeypatch.setattr(discover, "READERS", {"ashby": lambda company, name, get: boards.get(name, [])})
    pages = {"Beta": "https://beta.com/careers", "Gamma": "https://gamma.com/careers"}
    monkeypatch.setattr(tavily, "_open", StandInTavily(
        lambda body: [result(1, next(u for n, u in pages.items() if n in body["query"]))]))
    monkeypatch.setattr(tavily, "extract", lambda urls: {pages["Beta"]: "Apply: https://jobs.ashbyhq.com/beta-inc",
                                                         pages["Gamma"]: "Open roles: Senior Frontend Engineer, San Francisco"})
    monkeypatch.setattr(client, "ask", lambda *a, **k: {"pages": [{"company": "Gamma", "roles": [
        {"title": "Senior Frontend Engineer", "location": "San Francisco", "link": ""}]}]})
    problems = []
    found = sources.own_sources(["Acme", "Beta", "Gamma"], problems)
    assert (found["Acme"].system, found["Acme"].board) == ("ashby", "acme")  # its board, by name
    assert (found["Beta"].system, found["Beta"].board) == ("ashby", "beta-inc")  # the board its careers page links
    assert [p.title for p in found["Gamma"].page_roles] == ["Senior Frontend Engineer"] and problems == []


def test_refill_spends_nothing_while_a_trending_role_is_still_open(keyed, monkeypatch):
    jobs_store.replace_company("Acme", [(posting("Senior Frontend Engineer"), "frontend")], date.today().isoformat())
    store.replace([store.Company(name="Acme", group=pick.GROUPS[0], focus="", why="Hot.", source_url="", found_on="x")])
    monkeypatch.setattr(feed, "find", lambda *a: pytest.fail("searched while a trending role was open"))
    assert feed.refill(date.today()) == {"ran": False, "open": 1, "problems": []}


def test_refill_feeds_the_jobs_list_when_no_trending_role_is_left(keyed, monkeypatch):
    page_role = posting("Senior Frontend Engineer", company="Gamma").model_copy(update={"system": "Careers page"})
    monkeypatch.setattr(feed, "find", lambda profile, problems: [
        (a_pick("Acme"), sources.Source(system="ashby", board="acme")), (a_pick("Gamma"), sources.Source(page_roles=[page_role]))])
    report = feed.refill(date.today())
    assert report["ran"] and report["companies"] == 2 and report["boards_added"] == 1 and report["page_roles"] == 1
    assert ("ashby", "acme") in jobs_store.known_companies()["boards"]  # its board is read on every Refresh now
    assert [p.company for p, _, _ in jobs_store.postings()] == ["Gamma"]  # careers-page roles kept as a source
    assert set(labels.current()) == {"acme", "gamma"} and labels.current()["acme"].why == "Acme raised money."


def test_without_a_tavily_key_trending_is_off_not_failed(monkeypatch):
    monkeypatch.setattr(feed, "find", lambda *a: pytest.fail("searched without a key"))
    assert feed.refill(date.today()) == {"ran": False, "off": True, "problems": []}


def test_a_claude_or_tavily_problem_is_reported_and_the_refresh_goes_on(keyed, monkeypatch):
    def broken(profile, problems):
        raise client.Unavailable("Claude is paused: the cap is used.")
    monkeypatch.setattr(feed, "find", broken)
    assert feed.refill(date.today())["problems"] == ["Trending: Claude is paused: the cap is used."]


def test_the_jobs_list_labels_trending_roles_and_skips_their_age_rule():
    old = posting("Senior Frontend Engineer", posted="2026-01-02")
    kept = [(old, "frontend", "2026-01-02")]
    hot = {"acme": store.Company(name="Acme", group=pick.GROUPS[0], focus="", why="Raised a Series B.",
                                 source_url="https://techcrunch.com/1", found_on="x")}
    card = jobs(kept, load_profile(), date.today(), trending=hot)[0]
    assert card.trending and card.trending_why == "Raised a Series B." and card.fit != "skip"
    plain = jobs(kept, load_profile(), date.today())[0]
    assert not plain.trending and plain.fit == "skip" and "Posted more than" in plain.skip_reason
