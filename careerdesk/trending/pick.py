"""Claude picks the trending companies from the search results, ranked by how well they fit your role targets.

    pick(results, targets)  up to MAX_COMPANIES companies, best first: name, group, what it builds, why, public or
                            not, ticker, sources

Claude sees only the numbered search results and your targets (tracks, levels, area, whether you need
sponsorship), never the rest of your profile. Code then checks each pick: it must cite at least one result it
was given (its sources are those results' links), names are trimmed and de-duplicated, and a ticker must look
like one (it is checked against a live quote later).
"""

import re

from pydantic import BaseModel

from ..claude import client
from ..profile.model import TRACK_NAMES, Profile
from .tavily import Result

MAX_COMPANIES = 20
MAX_TOKENS = 8000  # 20 companies with group, focus, why and sources, plus Claude's thinking (4000 was cut off)
GROUPS = ["AI & breakout startups", "Scaleups & enterprise tech", "Remote-first companies"]
TICKER = re.compile(r"^[A-Z][A-Z.]{0,5}$")

RULES = """You pick the companies most worth a senior engineer's attention right now: companies actively hiring
software engineers, and companies tech people are talking about (funding, launches, fast growth), in the San
Francisco Bay Area or hiring remotely in the US. Established companies count as much as startups.

- Use only the numbered search results you are given. Every company you pick cites the result numbers that
  mention it. Never add a company or a fact the results don't show.
- Pick companies that build products and hire engineers. Not investors, media outlets, job sites, or
  companies only mentioned in passing.
- "group": "AI & breakout startups" (AI labs, applied AI, fast-growing startups), "Scaleups & enterprise tech"
  (later-stage and established companies), or "Remote-first companies" (hiring mainly remote).
- "focus": what the company builds, in a few words (for example "AI agents for customer service").
- Rank best first: fit with the person's role targets, then hiring signals and momentum the results show.
- "why": one plain sentence on what the results say (for example "Raised a $40M Series B to grow its
  engineering team") and why it fits the targets.
- "public": true only for a company listed on a stock exchange; then "ticker" is its symbol, else "".
- At most 20 companies, each once."""

TOOL = {"name": "pick_companies", "description": "The trending companies, best first.",
        "input_schema": {"type": "object", "required": ["companies"], "properties": {"companies": {
            "type": "array", "maxItems": MAX_COMPANIES, "items": {
                "type": "object", "required": ["name", "group", "focus", "why", "public", "ticker", "sources"],
                "properties": {
                    "name": {"type": "string"}, "group": {"type": "string", "enum": GROUPS},
                    "focus": {"type": "string"}, "why": {"type": "string"}, "public": {"type": "boolean"},
                    "ticker": {"type": "string"}, "sources": {"type": "array", "items": {"type": "integer"}}}}}}}}


class Link(BaseModel):
    title: str
    url: str


class Pick(BaseModel):
    name: str
    group: str  # one of GROUPS
    focus: str  # what it builds, in a few words
    why: str
    public: bool
    ticker: str
    sources: list[Link]


def targets(profile: Profile) -> str:
    """What Claude is told about you: role targets only."""
    p = profile.preferences
    tracks = ", ".join(TRACK_NAMES[t] for t in p.tracks)
    return (f"Role targets: {tracks} engineering (Product Engineer and Forward Deployed Engineer count as full-stack); "
            f"levels: {', '.join(p.levels)}; on-site or hybrid in: {', '.join(p.onsite_areas)}; remote in: {p.remote}; "
            f"needs visa sponsorship: {'yes' if p.needs_sponsorship else 'no'}.")


def pick(results: list[Result], profile: Profile) -> list[Pick]:
    """Claude's picks, checked. Raises client.Unavailable (no key, the cap, no usable answer)."""
    listed = "\n\n".join(f"[{n}] {r.title}\n{r.url}\n{r.published}\n{r.snippet}" for n, r in enumerate(results, 1))
    answer = client.ask("trending", RULES, targets(profile), f"The search results:\n\n{listed}", TOOL, max_tokens=MAX_TOKENS)
    picks, seen = [], set()
    for item in answer.get("companies") or []:
        name = str(item.get("name") or "").strip()[:80]
        cited = [results[n - 1] for n in item.get("sources") or [] if isinstance(n, int) and 1 <= n <= len(results)]
        if not name or name.lower() in seen or not cited:
            continue
        seen.add(name.lower())
        ticker = str(item.get("ticker") or "").strip().upper()
        public = bool(item.get("public")) and bool(TICKER.match(ticker))
        group = item.get("group") if item.get("group") in GROUPS else GROUPS[0]
        picks.append(Pick(name=name, group=group, focus=str(item.get("focus") or "").strip()[:80],
                          why=str(item.get("why") or "").strip()[:400], public=public,
                          ticker=ticker if public else "", sources=[Link(title=r.title, url=r.url) for r in cited[:3]]))
    return picks[:MAX_COMPANIES]
