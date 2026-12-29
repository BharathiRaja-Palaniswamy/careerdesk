"""Referrals: reading a pasted post, and drafting the request. Runs on the sample profile."""

import pytest
from fastapi.testclient import TestClient

from careerdesk.app import app
from careerdesk.profile.store import load_profile
from careerdesk.referral.draft import NOTE_LIMIT, draft
from careerdesk.referral.read import read

client = TestClient(app)
POST = """Senior Frontend Engineer
Acme · San Francisco, CA (Hybrid) · 2 days ago · 87 applicants

About the job
You'll build our customer app in React and TypeScript, with great CSS and accessibility."""


def test_a_pasted_post_gives_role_company_and_fit():
    found = read(POST, "https://www.linkedin.com/jobs/view/123", load_profile())
    assert (found.role, found.company, found.location, found.track) == (
        "Senior Frontend Engineer", "Acme", "San Francisco, CA (Hybrid)", "frontend")
    assert found.yours and found.score >= 70 and found.url.endswith("/123")


def test_a_link_is_kept_only_when_it_is_https_and_never_fetched(requests_made):
    assert read(POST, "javascript:alert(1)", load_profile()).url == ""
    assert requests_made == []


def test_the_note_fits_linkedins_limit_and_the_message_uses_a_real_resume_line():
    profile = load_profile()
    made = draft(profile, "frontend", "Senior Frontend Engineer", "Acme", "Priya Shah", "worked", "Contoso Shop")
    assert len(made.note) <= NOTE_LIMIT
    assert made.note.startswith("Hi Priya! It's been a while since we worked together at Contoso Shop.")
    assert "I'm a Senior Software Engineer at Northwind" in made.message
    assert "rebuilt the booking flow in React" in made.message  # the frontend version's first line, from the resume
    assert made.message.endswith("Alex")


def test_a_long_name_still_keeps_the_note_under_the_limit():
    made = draft(load_profile(), "ai", "Staff AI Product Engineer, Agents Platform" * 3, "A Very Long Company Name Inc",
                 "Alexandria", "met", "the AI Engineer World's Fair in San Francisco")
    assert len(made.note) <= NOTE_LIMIT


def test_a_cold_contact_is_asked_more_gently():
    made = draft(load_profile(), "ai", "AI Engineer", "Acme", "Sam", "cold", "")
    assert "I hope you don't mind me reaching out." in made.note and "quick chat" in made.note


def test_the_routes_read_and_draft():
    found = client.post("/api/referral/read", json={"text": POST}).json()
    made = client.post("/api/referral/draft", json={**{k: found[k] for k in ("track", "role", "company")},
                                                    "name": "Priya", "relation": "friend"}).json()
    assert made["note"].startswith("Hi Priya! Hope you're doing well!")
    assert client.post("/api/referral/read", json={"text": "short"}).status_code == 400


# Links

def test_a_linkedin_link_is_never_opened_and_says_why(requests_made):
    reply = client.post("/api/referral/read", json={"text": "https://www.linkedin.com/jobs/view/4012345678/"})
    assert reply.status_code == 400 and "LinkedIn's terms" in reply.json()["detail"]
    assert requests_made == []


def test_another_site_is_not_read():
    reply = client.post("/api/referral/read", json={"text": "https://careers.example.com/jobs/1"})
    assert reply.status_code == 400 and "Greenhouse, Lever and Ashby" in reply.json()["detail"]


def test_a_greenhouse_link_is_read_through_its_api():
    from careerdesk.referral.link import from_link
    asked = []

    def get(url):
        asked.append(url)
        return {"id": 77, "title": "Senior Frontend Engineer", "company_name": "Stripe", "location": {"name": "San Francisco, CA"},
                "absolute_url": "https://job-boards.greenhouse.io/stripe/jobs/77", "first_published": "2026-11-20T00:00:00Z",
                "content": "&lt;p&gt;React and TypeScript&lt;/p&gt;"}

    found = from_link("https://job-boards.greenhouse.io/stripe/jobs/77?gh_src=x", get)
    assert asked == ["https://boards-api.greenhouse.io/v1/boards/stripe/jobs/77?content=true"]
    assert (found.title, found.company, found.description) == ("Senior Frontend Engineer", "Stripe", "React and TypeScript")


def test_a_lever_and_an_ashby_link_are_read():
    from careerdesk.referral.link import from_link
    lever = {"id": "abc", "text": "Full Stack Engineer", "categories": {"location": "Remote, US"}, "workplaceType": "remote",
             "hostedUrl": "https://jobs.lever.co/acme/abc", "createdAt": 1795651200000, "descriptionPlain": "Node"}
    assert from_link("https://jobs.lever.co/acme/abc", lambda url: lever).company == "Acme"
    board = {"jobs": [{"id": "j-1", "title": "AI Engineer", "location": "SF", "jobUrl": "https://jobs.ashbyhq.com/acme-ai/j-1",
                       "publishedAt": "2026-11-21T00:00:00Z", "descriptionPlain": "LLMs"}]}
    assert from_link("https://jobs.ashbyhq.com/acme-ai/j-1", lambda url: board).company == "Acme Ai"


def test_a_job_embedded_in_a_company_site_is_read_from_its_board_not_the_site():
    from careerdesk.referral.link import board_guesses, from_link
    assert board_guesses("careers.tenex.ai") == ["tenex", "tenexai", "tenex-ai"]
    asked = []

    def get(url):
        asked.append(url)
        return {"jobs": [{"id": "162c", "title": "Senior Frontend Engineer", "location": "San Francisco",
                          "jobUrl": "https://jobs.ashbyhq.com/tenex/162c", "publishedAt": "2026-11-21T00:00:00Z",
                          "descriptionPlain": "React"}]}

    found = from_link("https://tenex.ai/careers/open-positions?ashby_jid=162c&utm_source=LinkedInJobPostings", get)
    assert found.title == "Senior Frontend Engineer" and found.company == "Tenex"
    assert all(u.startswith("https://api.ashbyhq.com/") for u in asked)  # never tenex.ai itself


def test_a_linkedin_connection_gets_a_plain_friendly_opening():
    made = draft(load_profile(), "frontend", "Senior Frontend Engineer", "Acme", "Priya Shah", "connection", "")
    assert made.message.startswith("Hi Priya,\n\nHope you're doing well!")
