"""LinkedIn is never contacted by CareerDesk: not by the fetcher, not by a browser it opens,
not from a pasted link. Reading LinkedIn by software is against its terms and can get an
account restricted; these tests keep it that way."""

import re
from pathlib import Path

import pytest

from careerdesk.apply.browser import can_open, is_linkedin
from careerdesk.jobs.catalog import ALLOWED_HOSTS
from careerdesk.jobs.fetch import FetchError, get_json
from careerdesk.referral.link import Unreadable, from_link

LINKS = ["https://www.linkedin.com/jobs/view/4012345678/", "https://linkedin.com/in/someone",
         "https://lnkd.in/abc123", "http://www.linkedin.com/feed/"]


def test_linkedin_is_not_an_allowed_source():
    assert not any("linkedin" in host or "lnkd" in host for host in ALLOWED_HOSTS)


@pytest.mark.parametrize("url", LINKS)
def test_the_fetcher_refuses_linkedin_before_any_request(url, requests_made):
    with pytest.raises(FetchError):
        get_json(url)
    assert requests_made == []


@pytest.mark.parametrize("url", LINKS)
def test_a_pasted_linkedin_link_is_never_opened(url):
    with pytest.raises(Unreadable):
        from_link(url, lambda u: pytest.fail("LinkedIn was fetched"))


@pytest.mark.parametrize("url", LINKS)
def test_no_browser_window_opens_on_linkedin_and_its_requests_are_blocked(url):
    assert not can_open(url)
    assert is_linkedin(url)
    assert is_linkedin("https://static.licdn.com/sc/h/script.js")  # LinkedIn's scripts and images
    assert is_linkedin("https://www.LinkedIn.com./jobs")  # a trailing dot or capitals don't hide it
    assert not is_linkedin("https://job-boards.greenhouse.io/x?ref=linkedin.com")  # only LinkedIn's own hosts
    assert not is_linkedin("https://notlinkedin.com/")


def test_every_window_careerdesk_opens_blocks_linkedin():
    source = Path("careerdesk/apply/browser.py").read_text()
    assert len(re.findall(r"\.new_context\(", source)) == 1  # only inside fresh_context, which blocks LinkedIn
    assert len(re.findall(r"fresh_context\(browser\)\.new_page", source)) == 2  # the application window and the form reader


def test_a_blocked_request_really_fails_in_a_browser():
    from playwright.sync_api import sync_playwright

    from careerdesk.apply.browser import fresh_context

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = fresh_context(browser).new_page()
        with pytest.raises(Exception):
            page.goto("https://www.linkedin.com/", timeout=5000)
        browser.close()
