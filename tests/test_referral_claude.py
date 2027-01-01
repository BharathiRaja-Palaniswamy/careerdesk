"""Referral drafts by Claude (D30, D41) with a stand-in Claude: a good draft is used; one that is too long, claims a
tool you don't have, or links anywhere but your own projects falls back to the template; no Claude, the template."""

from careerdesk.claude import client
from careerdesk.profile.store import load_profile
from careerdesk.referral.draft import draft

WORDS = ("thanks so much for considering this and happy to share more about the work anytime you have a minute " * 6).split()  # noqa


def message(extra=""):
    return "Hi Jane, hope you're well! I'm applying for the Senior Frontend Engineer role at Acme. " + extra + " ".join(WORDS[:70])


def answering(monkeypatch, note, msg):
    monkeypatch.setattr(client, "ask", lambda *a, **k: {"note": note, "message": msg})


def ask(posting=""):
    return draft(load_profile(), "frontend", "Senior Frontend Engineer", "Acme", "Jane Doe", posting)


def test_a_draft_that_passes_the_checks_is_used(monkeypatch):
    answering(monkeypatch, "Hi Jane! Applying for Senior Frontend Engineer at Acme. Would you refer me?", message())
    got = ask("React and design systems")
    assert got.by == "claude" and got.note.startswith("Hi Jane!") and got.message.startswith("Hi Jane, hope")


def test_a_draft_that_fails_a_check_is_the_template(monkeypatch):
    answering(monkeypatch, "x" * 301, message("I led our Kubernetes migration."))  # too long; a tool you don't have
    got = ask()
    assert got.by == "code" and len(got.note) <= 300 and "Kubernetes" not in got.message


def test_only_your_own_project_links_are_allowed(monkeypatch):
    answering(monkeypatch, "Hi Jane! See https://evil.example.com and refer me for Senior Frontend Engineer at Acme?",
              message())
    got = ask()
    assert "evil.example.com" not in got.note and got.by == "claude"  # the note fell back, the message was kept


def test_without_claude_the_template_is_used(monkeypatch):
    def off(*a, **k):
        raise client.Unavailable("Claude is off")
    monkeypatch.setattr(client, "ask", off)
    assert ask().by == "code"



def test_a_sentence_start_after_a_blank_line_and_a_link_ending_a_sentence_are_fine(monkeypatch):
    link = next((p.link for p in load_profile().projects if p.link), "")
    msg = message(f"See {link}.") + "\n\nWould you be open to referring me?" if link else message() + "\n\nWould you refer me?"
    answering(monkeypatch, "Hi Jane! Applying for Senior Frontend Engineer at Acme. Would you refer me?", msg)
    assert ask().message == msg  # kept: "Would" starts a line, the period ends the sentence


def test_a_message_with_resume_metrics_falls_back_to_the_template(monkeypatch):
    answering(monkeypatch, "Hi Jane! Applying for Senior Frontend Engineer at Acme. Would you refer me?",
              message("I cut regressions by 50% last year."))
    got = ask()
    assert "50%" not in got.message and got.note.startswith("Hi Jane!")  # the note was kept, the message wasn't
