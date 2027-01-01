"""The Discord agent, its tools and the Ready news: a stand-in Claude, board and Discord. No real requests."""

from datetime import date
from types import SimpleNamespace

import pytest

from careerdesk.discord import agent, find, images, matches, ready, store, tools
from careerdesk.jobs.fetch import FetchError
from careerdesk.jobs.model import Posting
from careerdesk.review import agent as review_agent, queue as review

TODAY = date(2026, 12, 19)
THREAD = "500"
STRIPE = {"jobs": [
    {"id": 1, "title": "Senior Frontend Engineer, Dashboard", "location": {"name": "Remote, US"},
     "absolute_url": "https://job-boards.greenhouse.io/stripe/jobs/1", "first_published": "2026-12-15T10:00:00Z",
     "content": "React and TypeScript for our dashboard."},
    {"id": 2, "title": "Staff Full Stack Engineer, Billing", "location": {"name": "San Francisco, CA"},
     "absolute_url": "https://job-boards.greenhouse.io/stripe/jobs/2", "first_published": "2026-12-14T10:00:00Z",
     "content": "Node.js and React across billing."},
    {"id": 3, "title": "Senior Frontend Engineer, Checkout", "location": {"name": "New York, NY"},
     "absolute_url": "https://job-boards.greenhouse.io/stripe/jobs/3", "first_published": "2026-12-14T10:00:00Z",
     "content": "React for checkout."},
    {"id": 4, "title": "Account Executive", "location": {"name": "Remote, US"},
     "absolute_url": "https://job-boards.greenhouse.io/stripe/jobs/4", "first_published": "2026-12-14T10:00:00Z",
     "content": "Sales."}]}


def board(url):
    if url.startswith("https://boards-api.greenhouse.io/v1/boards/stripe/jobs"):
        return STRIPE
    raise FetchError("not on this stand-in board: 404")


def never(url):
    raise AssertionError(f"nothing should be fetched: {url}")


@pytest.fixture(autouse=True)
def quiet(monkeypatch):
    monkeypatch.setattr(review_agent, "wake", lambda: None)


def session(get=board):
    return tools.Session(THREAD, get=get, today=TODAY)


# The tools

def test_find_roles_lists_your_kind_that_pass_your_rules_and_counts_the_rest():
    said = find.find_roles(session(), "Stripe")
    assert "4 open roles, 2 of the user's kind pass their rules" in said
    assert "1 more of their kind break a rule (Location: 1)" in said
    assert "m1 · Senior Frontend Engineer, Dashboard" in said and "m2 · Staff Full Stack Engineer, Billing" in said
    assert "Account Executive" not in said and "Checkout" not in said


def test_find_roles_narrows_by_place_the_way_your_rules_mean_it():
    said = find.find_roles(session(), "Stripe", place="SF")
    assert "Billing" in said and "Dashboard" not in said


def test_a_specific_title_that_breaks_a_rule_is_shown_with_the_rule():
    said = find.find_roles(session(), "Stripe", title="Frontend Engineer Checkout")
    first = said.splitlines()[1]
    assert "Checkout" in first and "breaks your rules: Location" in first


def test_asked_to_see_them_roles_that_break_a_rule_are_listed_and_marked():
    said = find.find_roles(session(), "Stripe", include_rule_breakers=True)
    lines = said.splitlines()[1:]
    assert len(lines) == 3 and "breaks your rules: Location" in lines[-1] and "Checkout" in lines[-1]


def test_a_company_without_a_readable_board_says_so():
    assert "no Greenhouse, Lever or Ashby board" in find.find_roles(session(), "Nowhere Corp")


def test_queue_takes_only_ids_found_in_this_thread_and_marks_them_from_discord():
    find.find_roles(session(), "Stripe")
    said = tools.queue(session(), ["m1", "m9"])
    assert "m1: queued" in said and "m9: not a match from this thread" in said
    entry = review.get("greenhouse:stripe:1")
    assert entry.job.source == "discord" and entry.job.url.endswith("/jobs/1")
    assert matches.in_thread(THREAD)[0].job_id == "greenhouse:stripe:1"


def test_at_most_five_are_queued_per_message():
    s = session()
    for n in range(6):
        matches.add(THREAD, Posting(key=f"k{n}", system="Greenhouse", company="Acme",
                    title="Senior Frontend Engineer", location="Remote, US", setup="remote", url="", posted="2026-12-18",
                    description="React"), "frontend", 80, "")
    said = tools.queue(s, [f"m{n}" for n in range(1, 7)])
    assert said.count("queued;") == 5 and "5 per message at most" in said


ASHBY = {"jobs": [{"id": "aff2de75", "title": "Senior Software Engineer, Frontend", "location": "San Francisco",
                   "workplaceType": "Hybrid", "jobUrl": "https://jobs.ashbyhq.com/geniusai/aff2de75",
                   "publishedAt": "2026-12-15T10:00:00Z", "descriptionPlain": "React and TypeScript for local businesses."}]}


def test_a_board_link_is_read_and_becomes_a_match():
    def ashby(url):
        assert url.startswith("https://api.ashbyhq.com/posting-api/job-board/geniusai")
        return ASHBY

    said = tools.read_post(session(get=ashby), "https://jobs.ashbyhq.com/geniusai/aff2de75?departmentId=x")
    assert "m1 · Senior Software Engineer, Frontend · San Francisco" in said
    assert matches.in_thread(THREAD)[0].posting.key.endswith(":aff2de75")


def test_a_linkedin_link_is_never_fetched():
    said = tools.read_post(session(get=never), "https://www.linkedin.com/jobs/view/4123456789")
    assert "can't open LinkedIn links" in said


# The agent loop, with Claude standing in

def block(kind, **fields):
    return SimpleNamespace(type=kind, **fields)


@pytest.fixture
def claude(monkeypatch):
    """Claude, standing in: each call returns the next scripted answer; every request is kept."""
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    sent = []

    def script(*answers):
        import anthropic
        replies = iter(answers)

        class Messages:
            def create(self, **request):
                sent.append(request)
                return SimpleNamespace(content=next(replies), usage=SimpleNamespace(
                    input_tokens=3000, output_tokens=300, cache_creation_input_tokens=0, cache_read_input_tokens=0))
        monkeypatch.setattr(anthropic, "Anthropic", lambda **kwargs: SimpleNamespace(messages=Messages()))
        return sent
    return script


def test_an_open_request_is_searched_listed_then_queued_on_your_choice(claude):
    sent = claude(
        [block("tool_use", id="t1", name="find_roles", input={"company": "Stripe"})],
        [block("text", text="Stripe has 2 that fit:\n1. Senior Frontend, Dashboard · Remote\n2. Staff Full Stack · SF\nWhich?")],
        [block("tool_use", id="t2", name="queue", input={"ids": ["m1"]})],
        [block("text", text="Queued Senior Frontend, Dashboard. I'll tell you when it's ready.")])
    store.add_message("501", THREAD, "you", "I'm interested in Stripe. Find any matching role and get it ready.")
    first = agent.respond(THREAD, session())
    assert first.endswith("Which?") and review.entries() == []
    tool_result = sent[1]["messages"][-1]["content"][0]
    assert tool_result["type"] == "tool_result" and "m1 · Senior Frontend Engineer, Dashboard" in tool_result["content"]

    store.add_message("502", THREAD, "careerdesk", first)
    store.add_message("503", THREAD, "you", "1")
    assert agent.respond(THREAD, session()).startswith("Queued")
    assert "Matches found earlier in this thread" in sent[2]["system"][0]["text"]  # how "1" is understood
    assert [e.job.job_id for e in review.entries()] == ["greenhouse:stripe:1"]


def test_claude_sees_the_thread_not_your_profile(claude):
    sent = claude([block("text", text="Which company?")])
    store.add_message("501", THREAD, "you", "find me something")
    agent.respond(THREAD, session())
    seen = str(sent[0]["system"]) + str(sent[0]["messages"])
    assert "Alex Rivera" not in seen and [t["name"] for t in sent[0]["tools"]] == ["find_roles", "read_post", "queue"]


def test_a_screenshot_goes_to_claude_with_your_message(claude, monkeypatch, tmp_path):
    sent = claude([block("text", text="That's a Senior Frontend role at Stripe. Want me to look on Stripe's board?")])
    shot = tmp_path / "shot.png"
    shot.write_bytes(b"\x89PNG")
    monkeypatch.setattr(images, "recent", lambda thread, ids: [
        {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "iVBORw=="}}] if ids else [])
    store.add_message("501", THREAD, "you", "I find this\n[screenshot attached]")
    agent.respond(THREAD, session())
    content = sent[0]["messages"][-1]["content"]
    assert content[0]["type"] == "image" and content[-1] == {"type": "text", "text": "I find this\n[screenshot attached]"}


def test_without_claude_the_reply_says_so_and_retry_works_later():
    store.add_message("501", THREAD, "you", "I'm interested in Stripe")
    assert "retry" in agent.respond(THREAD, session())


def test_a_loop_that_never_settles_stops(claude):
    claude(*[[block("tool_use", id=f"t{n}", name="find_roles", input={"company": "Stripe"})] for n in range(agent.MAX_ROUNDS)])
    store.add_message("501", THREAD, "you", "Stripe")
    assert agent.respond(THREAD, session()) == agent.UNFINISHED


# Ready news

def test_the_thread_hears_once_when_a_queued_job_is_ready():
    find.find_roles(session(), "Stripe")
    tools.queue(session(), ["m1"])
    entry = review.get("greenhouse:stripe:1")
    entry.status, entry.worded_by, entry.reworded = "ready", "claude", [{"before": "a", "after": "b"}]
    entry.questions = ["Why Stripe?"]
    review.save(entry)
    posted = []

    def discord(method, path, body):
        posted.append((path, body["content"]))
        return {"id": str(600 + len(posted))}

    assert ready.tell(discord) == 1 and ready.tell(discord) == 0  # once
    path, text = posted[0]
    assert path == f"/channels/{THREAD}/messages"
    assert text.startswith("Ready: Senior Frontend Engineer, Dashboard at Stripe") and "1 lines rewritten in one voice" in text
    assert "Why Stripe?" in text
