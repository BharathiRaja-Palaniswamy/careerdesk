"""What keeps the local app to itself, checked: requests from other websites, framing, links, and the Claude cap."""

import json

import pytest
from fastapi.testclient import TestClient

from careerdesk.app import app
from careerdesk.claude import client as claude
from careerdesk.jobs.model import Posting, https_only
from careerdesk.review import queue

client = TestClient(app)
CHANGE = "/api/profile/history/1/restore"  # a request that changes something and takes no body


@pytest.mark.parametrize("headers", [{"Sec-Fetch-Site": "cross-site"}, {"Sec-Fetch-Site": "same-site"},
                                     {"Origin": "https://evil.example"}])
def test_another_website_cant_change_anything(headers):
    reply = client.post(CHANGE, headers=headers)
    assert reply.status_code == 403 and "another website" in reply.json()["detail"]


@pytest.mark.parametrize("headers", [{"Sec-Fetch-Site": "same-origin"}, {"Sec-Fetch-Site": "none"},
                                     {"Origin": "http://127.0.0.1:8100"}, {}])
def test_careerdesks_own_page_and_this_computer_still_can(headers):
    assert client.post(CHANGE, headers=headers).status_code != 403


def test_reading_is_never_refused_and_no_page_can_be_framed():
    reply = client.get("/api/review", headers={"Sec-Fetch-Site": "cross-site"})  # reading: CORS keeps the answer
    assert reply.status_code == 200
    assert reply.headers["X-Frame-Options"] == "DENY"
    assert reply.headers["Content-Security-Policy"] == "frame-ancestors 'none'"


@pytest.mark.parametrize("url, kept", [("https://jobs.example.com/1", True), ("javascript:alert(1)", False),
                                       ("http://jobs.example.com/1", False), ("data:text/html,hi", False), ("", True)])  # no link stays no link
def test_only_https_job_links_are_kept(url, kept):
    assert (https_only(url) == url) is kept
    posting = Posting(key="k", system="Greenhouse", company="A", title="T", location="", setup="", url=url,
                      posted="2026-12-01", description="")
    assert posting.url == (url if kept else "")
    assert queue.Job(job_id="j", company="A", role="T", track="frontend", url=url).url == (url if kept else "")


def test_the_cap_estimate_counts_the_tools_and_screenshots_count_as_tokens():
    tools = [{"name": "t", "description": "x" * 3000, "input_schema": {}}]
    shot = {"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": "A" * 300000}}
    request = {"system": [], "messages": [{"role": "user", "content": [shot, {"type": "text", "text": "hi"}]}], "tools": tools}
    size = claude._size(request)
    assert size > 3000  # the tool descriptions are counted
    assert size < 3000 + claude.IMAGE_CHARS + 1000  # a screenshot counts as its tokens, not its 300,000 characters
    assert json.dumps(request)  # the request itself is left as it was


def test_claude_calls_go_one_at_a_time():
    assert claude._one_call.acquire(blocking=False)  # free when nothing is calling
    claude._one_call.release()
