"""Reading a job board over the internet, safely.

Only these hosts are ever asked, only over HTTPS, and only for JSON:

    boards-api.greenhouse.io   Greenhouse's public job board API
    api.lever.co               Lever's public postings API
    api.ashbyhq.com            Ashby's public job board API
    api.adzuna.com             Adzuna's job search API (with your key; terms allow personal job search)
    hn.algolia.com             Hacker News search, for the monthly "Who is hiring?" thread
    remotive.com               Remotive's public remote jobs API

(The list lives in catalog.py, with each source's limits, cost and terms.)

Every request has a timeout and a size cap, and says who is asking (some boards
refuse requests that don't). Anything else is refused before a request is made, and a
redirect is followed only to another allowed host.
An error names only the host and the HTTP status, never the address: an Adzuna
address carries your key.
"""

import json
import urllib.request
from urllib.parse import urlparse

from .catalog import ALLOWED_HOSTS  # every source CareerDesk may read, and why (catalog.py)
TIMEOUT_SECONDS = 20
MAX_BYTES = 25 * 1024 * 1024  # the largest boards, with full descriptions, are a few MB
USER_AGENT = "CareerDesk/0.1 (personal job search)"


class FetchError(Exception):
    """A board that couldn't be read, with the reason."""


class _AllowedRedirects(urllib.request.HTTPRedirectHandler):
    """A redirect is followed only to another allowed host, over HTTPS; anything else is refused."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        parts = urlparse(newurl)
        if parts.scheme != "https" or parts.hostname not in ALLOWED_HOSTS:
            raise FetchError(f"{urlparse(req.full_url).hostname}: refused a redirect to {parts.hostname}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_open = urllib.request.build_opener(_AllowedRedirects).open


def get_json(url: str):
    """The JSON at `url`, from an allowed host only."""
    parts = urlparse(url)
    if parts.scheme != "https" or parts.hostname not in ALLOWED_HOSTS:
        raise FetchError(f"Not an allowed job board address: {url}")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
    try:
        with _open(request, timeout=TIMEOUT_SECONDS) as response:
            body = response.read(MAX_BYTES + 1)
    except Exception as error:  # network, HTTP status, timeout: all mean "couldn't read this board"
        raise FetchError(f"{parts.hostname}: {getattr(error, 'code', type(error).__name__)}") from error
    if len(body) > MAX_BYTES:
        raise FetchError(f"{parts.hostname}: response too large")
    try:
        return json.loads(body)
    except ValueError as error:
        raise FetchError(f"{parts.hostname}: not JSON") from error
