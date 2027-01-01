"""Claude in CareerDesk: the cap, the truth check, and the resume chat. No test calls the real API."""

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from careerdesk.app import app
from careerdesk.claude import client, resume_chat, usage
from careerdesk.claude.truth import problems
from careerdesk.profile.store import load_profile

SOURCE = "Built an LLM assistant at Northwind that cut response time by 35%, in React and Node.js."


# The truth check

def test_rephrasing_your_own_facts_passes():
    assert problems("Cut response time 35% with an LLM assistant built in React", SOURCE) == []
    assert problems("A React-based LLM assistant at Northwind", SOURCE) == []  # hyphenated: checked part by part


@pytest.mark.parametrize("text, reason", [
    ("Cut response time by 60% with an LLM assistant", "60"),
    ("Built an LLM assistant in Rust", "Rust"),
    ("Built an LLM assistant used by Salesforce", "Salesforce"),
])
def test_a_new_number_tool_or_name_is_caught(text, reason):
    assert any(reason in p for p in problems(text, SOURCE))


# The cap and the call

class FakeAnthropic:
    """Stands in for the SDK: returns one tool_use answer and a usage record."""
    calls = 0

    def __init__(self, answer, stop_reason="tool_use"):
        self.answer, self.stop_reason = answer, stop_reason

    def __call__(self, **kwargs):
        outer = self

        class Messages:
            def create(self, **request):
                FakeAnthropic.calls += 1
                outer.request = request
                return SimpleNamespace(
                    stop_reason=outer.stop_reason, content=[SimpleNamespace(type="tool_use", name=request["tools"][0]["name"], input=outer.answer)],
                    usage=SimpleNamespace(input_tokens=2000, output_tokens=300, cache_creation_input_tokens=0,
                                          cache_read_input_tokens=0))
        return SimpleNamespace(messages=Messages())


@pytest.fixture
def claude_on(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")

    def install(answer, stop_reason="tool_use"):
        import anthropic
        fake = FakeAnthropic(answer, stop_reason)
        monkeypatch.setattr(anthropic, "Anthropic", fake)
        return fake
    return install


def test_without_a_key_claude_is_off_and_nothing_is_called():
    with pytest.raises(client.Unavailable, match="ANTHROPIC_API_KEY"):
        client.ask("test", "rules", "context", "hi", resume_chat.TOOL)


def test_an_answer_cut_off_at_its_length_limit_is_refused_and_still_counted(claude_on):
    claude_on({"reply": "partial"}, stop_reason="max_tokens")
    with pytest.raises(client.Unavailable, match="cut off"):
        client.ask("test", "rules", "context", "hi", resume_chat.TOOL)
    assert usage.this_month() > 0  # it was billed, so it's recorded


def test_a_call_is_recorded_with_its_cost(claude_on):
    claude_on({"reply": "ok", "edits": []})
    client.ask("test", "rules", "context", "hi", resume_chat.TOOL)
    assert usage.this_month() == pytest.approx(usage.cost("claude-sonnet-5-5", 2000, 300))  # $0.007


def test_at_the_cap_no_call_is_made(claude_on, monkeypatch):
    fake = claude_on({"reply": "ok", "edits": []})
    monkeypatch.setenv("CAREERDESK_CLAUDE_MONTHLY_CAP", "0.001")
    before = FakeAnthropic.calls
    with pytest.raises(client.Unavailable, match="paused"):
        client.ask("test", "rules", "context", "hi", resume_chat.TOOL)
    assert FakeAnthropic.calls == before


def test_the_request_offers_one_tool_with_the_profile_cached(claude_on):
    fake = claude_on({"reply": "ok", "edits": []})
    client.ask("test", "rules", "the profile", "hi", resume_chat.TOOL)
    assert fake.request["tool_choice"] == {"type": "auto"} and [t["name"] for t in fake.request["tools"]] == ["propose_edits"]
    assert "Always answer by calling the propose_edits tool" in fake.request["system"][0]["text"]
    assert fake.request["system"][1]["cache_control"] == {"type": "ephemeral"}
    assert fake.request["model"] == "claude-sonnet-5-5" and fake.request["max_tokens"] <= 1500


# The resume chat

def test_claudes_edits_are_checked_and_an_invented_claim_is_left_out(claude_on):
    claude_on({"reply": "I moved the booking line up and tightened the summary.", "edits": [
        {"kind": "move_bullet", "find": "booking flow in React"},
        {"kind": "set_summary", "track": "ai", "text": "Product engineer who shipped LLM features to 5M users."},
        {"kind": "reword_bullet", "find": "no such line anywhere", "text": "Anything"},
    ]})
    proposal = resume_chat.understand("lead with booking, punchier summary", load_profile())
    assert [e.kind for e in proposal.edits] == ["move_bullet"]
    assert "5M" in proposal.reply or "5" in proposal.reply  # the invented number, named
    assert "No line contains" in proposal.reply


def test_the_chat_falls_back_to_the_fixed_commands_without_claude():
    reply = TestClient(app).post("/api/profile/chat", json={"message": "add skill GraphQL"}).json()
    assert reply["changes"] == ["Add skill: GraphQL"]
    help_reply = TestClient(app).post("/api/profile/chat", json={"message": "make it sound better"}).json()
    assert help_reply["edits"] == [] and "ANTHROPIC_API_KEY" in help_reply["reply"]


def test_the_status_shows_spending_and_the_cap():
    found = TestClient(app).get("/api/claude").json()
    assert found == {"on": False, "model": "claude-sonnet-5-5", "spent": 0.0, "cap": 5.0}


def test_a_known_name_ending_a_sentence_is_still_known():
    from careerdesk.claude.truth import problems
    assert problems("I led frontend work at Acme.", "Worked at Acme on the web app") == []
    assert problems("I led frontend work at Globex.", "Worked at Acme on the web app") == ["“Globex” isn't in your profile"]
