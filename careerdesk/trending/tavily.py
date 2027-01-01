"""Tavily's API (docs.tavily.com/documentation/api-reference), the only host Trending asks.

    search(query, **options)  up to 20 results: title, url, snippet, published date (1 credit, basic)
    extract(urls)             the text of up to 20 pages, as Markdown (links kept), by URL (1 credit per 5 pages read)

Settings: TAVILY_API_KEY in .env (free plan: 1,000 credits a month).
Every search excludes LinkedIn (the domains below), and code drops any result from it or any link that isn't
https. Only api.tavily.com is asked, over HTTPS, with a timeout and a size cap; a redirect is refused. The key
is sent only to Tavily, in the Authorization header; an error never contains it.
"""

import json
import urllib.request
from urllib.parse import urlparse

from pydantic import BaseModel

from ..config import setting

API = "https://api.tavily.com"
MAX_PAGE_CHARS = 20000  # a careers page's text kept for reading
NEVER = ["linkedin.com", "licdn.com", "lnkd.in"]  # never searched, never shown (CareerDesk never touches LinkedIn)
TIMEOUT_SECONDS = 30
MAX_BYTES = 2 * 1024 * 1024
REASONS = {401: "Tavily refused the key. Check TAVILY_API_KEY in .env.",
           429: "Tavily is busy. Try again in a minute.",
           432: "Your Tavily plan's monthly credits are used up.",
           433: "Your Tavily pay-as-you-go limit is reached."}


class Unavailable(Exception):
    """Tavily can't be used right now, with the reason (no key, the plan's limit, a network problem)."""


class Result(BaseModel):
    title: str
    url: str
    snippet: str
    published: str = ""


class _NoRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise Unavailable("Tavily answered with a redirect, which isn't followed.")


_open = urllib.request.build_opener(_NoRedirects).open


def allowed(url: str) -> bool:
    """An https link that isn't LinkedIn's."""
    parts = urlparse(url)
    host = (parts.hostname or "").lower()
    return parts.scheme == "https" and not any(host == d or host.endswith("." + d) for d in NEVER)


def _post(path: str, body: dict) -> dict:
    key = setting("TAVILY_API_KEY")
    if not key:
        raise Unavailable("Trending is off: add TAVILY_API_KEY to CareerDesk's .env to turn it on.")
    request = urllib.request.Request(f"{API}/{path}", data=json.dumps(body).encode(), method="POST", headers={
        "Authorization": f"Bearer {key}", "Content-Type": "application/json", "Accept": "application/json"})
    try:
        with _open(request, timeout=TIMEOUT_SECONDS) as response:
            raw = response.read(MAX_BYTES + 1)
    except Unavailable:
        raise
    except Exception as error:  # HTTP status, network, timeout
        code = getattr(error, "code", None)
        raise Unavailable(REASONS.get(code, f"Tavily couldn't answer ({code or type(error).__name__}).")) from None
    if len(raw) > MAX_BYTES:
        raise Unavailable("Tavily's answer was too large.")
    return json.loads(raw)


def search(query: str, **options) -> list[Result]:
    """One search. `options` are Tavily's own fields: topic, time_range, include_domains, max_results...
    LinkedIn is always added to exclude_domains."""
    body = {"query": query, "search_depth": "basic", **options,
            "exclude_domains": sorted(set(options.get("exclude_domains", [])) | set(NEVER))}
    found = _post("search", body).get("results") or []
    return [Result(title=str(r.get("title") or "")[:200], url=r["url"], snippet=str(r.get("content") or "")[:600],
                   published=str(r.get("published_date") or "")) for r in found if allowed(str(r.get("url", "")))]


def extract(urls: list[str]) -> dict[str, str]:
    """Each page's text (Markdown, links kept), by URL; a page that couldn't be read is left out.
    Only allowed links are sent (never LinkedIn's), at most 20."""
    wanted = [u for u in dict.fromkeys(urls) if allowed(u)][:20]
    if not wanted:
        return {}
    answer = _post("extract", {"urls": wanted, "extract_depth": "basic", "format": "markdown"})
    return {r["url"]: str(r.get("raw_content") or "")[:MAX_PAGE_CHARS] for r in answer.get("results") or []
            if r.get("url") in wanted}
