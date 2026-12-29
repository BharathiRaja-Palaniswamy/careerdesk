"""A job link you paste: read it when it's a company's own job board, refuse it politely otherwise.

    job-boards.greenhouse.io/{board}/jobs/{id}   Greenhouse's public API, that one job
    boards.greenhouse.io/{board}/jobs/{id}
    jobs.lever.co/{board}/{id}                   Lever's public API, that one job
    jobs.ashbyhq.com/{board}/{id}                Ashby's public API (the board's jobs; this one is found by id)
    a company's own careers page with ?ashby_jid=   an Ashby or Greenhouse job embedded in the company's site.
      or ?gh_jid= in it                         The page itself isn't opened (it isn't an allowed source);
                                                the board's name is worked out from the site's address
                                                (tenex.ai -> "tenex") and the job is read from the board's API
    linkedin.com/...                             never opened: LinkedIn's terms forbid automated reading
    anything else                                not read: only these boards are allowed sources (catalog.py)

Every request goes through the same safe fetcher as the Jobs list: allowed hosts, HTTPS,
timeouts and size caps.
"""

import re
from urllib.parse import parse_qs, urlparse

from ..jobs.fetch import FetchError, get_json
from ..jobs.hn import name_for
from ..jobs.model import Posting
from ..jobs.sources import Get, ashby, greenhouse, lever


class Unreadable(ValueError):
    """A link CareerDesk won't or can't read, with what to do instead."""


LINKEDIN = "I can't open LinkedIn links: LinkedIn's terms don't allow apps to read it. " \
           "Copy the post's text and paste it here (you can keep the link on a line of its own)."
OTHER = "I can read job links from Greenhouse, Lever and Ashby (many companies' own job pages). " \
        "For this one, paste the post's text instead."


def from_link(url: str, get: Get = get_json) -> Posting:
    parts = urlparse(url.strip())
    host = (parts.hostname or "").lower()
    path = [p for p in parts.path.split("/") if p]
    if host.endswith("linkedin.com") or host == "lnkd.in":  # lnkd.in: LinkedIn's short links
        raise Unreadable(LINKEDIN)
    if parts.scheme != "https":
        raise Unreadable(OTHER)
    if host in ("job-boards.greenhouse.io", "boards.greenhouse.io") and len(path) >= 3 and path[1] == "jobs":
        board, job = path[0], path[2]
        found = get(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs/{job}?content=true")
        company = found.get("company_name") or name_for("", board)
        return greenhouse(company, board, lambda _: {"jobs": [found]})[0]
    if host == "jobs.lever.co" and len(path) >= 2:
        board, job = path[0], path[1]
        found = get(f"https://api.lever.co/v0/postings/{board}/{job}?mode=json")
        return lever(name_for("", board), board, lambda _: [found])[0]
    if host == "jobs.ashbyhq.com" and len(path) >= 2:
        board, job = path[0], path[1]
        for posting in ashby(name_for("", board), board, get):
            if posting.key.endswith(f":{job}"):
                return posting
        raise Unreadable("That Ashby job isn't open any more, or the link is incomplete. Paste the post's text instead.")
    query = parse_qs(parts.query)
    if "ashby_jid" in query or "gh_jid" in query:
        return _embedded(host, query, get)
    raise Unreadable(OTHER)


def board_guesses(host: str) -> list[str]:
    """Board names a company's own site likely uses: careers.tenex.ai -> tenex, tenexai, tenex-ai."""
    labels = [label for label in host.split(".") if label not in ("www", "careers", "jobs")]
    if len(labels) < 2:
        return []
    name, tld = labels[-2], labels[-1]
    return list(dict.fromkeys([name, f"{name}{tld}", f"{name}-{tld}"]))


def _embedded(host: str, query: dict, get: Get) -> Posting:
    """A job embedded in a company's own careers page, read from its board's API (never from the page)."""
    for board in board_guesses(host):
        try:
            if "ashby_jid" in query:
                job = query["ashby_jid"][0]
                for posting in ashby(name_for("", board), board, get):
                    if posting.key.endswith(f":{job}"):
                        return posting
            else:
                found = get(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs/{query['gh_jid'][0]}?content=true")
                return greenhouse(found.get("company_name") or name_for("", board), board, lambda _: {"jobs": [found]})[0]
        except FetchError:
            continue  # not this board name: try the next
    raise Unreadable("That job is on the company's own careers page, and I couldn't find it on its Ashby or "
                     "Greenhouse board. Paste the post's text instead.")


def only_link(text: str) -> str:
    """The link, when what you pasted is nothing but one link; else ""."""
    text = text.strip()
    return text if re.fullmatch(r"https?://\S+", text) else ""
