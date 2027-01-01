"""The Jobs screen's list: kept postings, merged, checked and scored.

    merged    the same role at the same company posted more than once (often one
              posting per office) is one card: "Seen on" lists every board, and
              every place it was posted is in its location
    checked   your rules (rules.hidden_reason): a role that breaks one is sent with the reason
    scored    the fit score and its reasons (score.fit), from your profile as it is now
    weighed   the company's weight (company.py) and the rank: 70% fit, 30% company
    folded    of several shown roles at one company in one track, the most recent is the card (D44)
              and the rest are counted on it ("+N similar") and marked folded
    trending  a role at a trending company carries its label and why now; Trending decides what that means
              (careerdesk/trending/labels.py), including that the age rule doesn't apply to it

The track, the rules and the score are all worked out again on every read, so a change
to your profile or to a rule changes the list at once, without reading the boards again.
"""

import re
from datetime import date

from pydantic import BaseModel

from ..profile.model import Profile
from .company import rank, weights
from .h1b import employer_key
from .model import Posting
from .rules import BAY_AREA, NOT_US, STAFF, US, hidden_reason, track as track_of
from .score import fit
from ..trending import labels as trending_labels


class Job(BaseModel):
    """One card. The fields the page reads (web/js/jobcard.js)."""

    id: str
    company: str
    role: str
    track: str
    level: str  # "staff" or "senior"
    location: str
    setup: str
    posted_days: int
    seen_on: list[str]
    fit: str  # "strong", "stretch", "low", or "skip" when a rule hides it
    score: int
    company_score: int = 0
    company_why: list[str] = []
    rank: int = 0  # the order of the list (after your stars): 70% fit, 30% company
    similar: int = 0
    folded: bool = False
    first_seen: str = ""  # the day CareerDesk first found it
    new: bool = False  # first found in the last NEW_DAYS days: listed first
    dismissed: bool = False  # you said "Not interested"
    pay: str
    skip_reason: str = ""
    why: list[str]
    gaps: list[str]
    url: str
    shortened: bool = False  # the description is a snippet (Adzuna): check sponsorship on the posting
    h1b_filings: int | None = None  # Department of Labor data: a later step
    h1b_median: str | None = None
    warn: str | None = None  # California WARN notices: a later step
    trending: bool = False  # at a trending company (trending/labels.py)
    trending_why: str = ""  # why now, from the search results
    trending_source: str = ""  # the result that says so


PLACE_SUFFIX = re.compile(r"\s[-–—]\s([^-–—]+)$")


def _without_place(title: str) -> str:
    """A trailing " - <place>" removed: "Software Engineer - Aarhus, Denmark" -> "Software Engineer". It counts as a
    place when it reads like one ("City, ST", a Bay Area city, a country, the US, remote); "- Payments" stays."""
    while (found := PLACE_SUFFIX.search(title)):  # "... - Remote - US": both parts are places
        tail = found.group(1)
        if not ("," in tail or "remote" in tail.lower() or BAY_AREA.search(tail) or NOT_US.search(tail) or US.search(tail)):
            break
        title = title[:found.start()]
    return title


def _same_role(title: str) -> str:
    """A title reduced to what makes it a role: "Sr. Frontend Engineer (Remote)" -> "senior frontend engineer"; the
    same role posted once per city ("... - Austin, TX", "... - Denver, CO") is one role."""
    title = re.sub(r"\(.*?\)", "", _without_place(title).lower())
    title = re.sub(r"\bsr\b\.?", "senior", title)
    return " ".join(re.findall(r"[a-z0-9+#]+", title))


def _same_company(name: str) -> str:
    """ "Stripe, Inc." and "Stripe" are one company."""
    name = re.sub(r"\b(inc|llc|ltd|corp|corporation|co)\b\.?", "", name.lower())
    return "".join(re.findall(r"[a-z0-9]+", name))


def _merge(kept: list[tuple[Posting, str, str]]) -> list[tuple[Posting, str, str, list[str]]]:
    groups: dict[tuple[str, str], list[tuple[Posting, str, str]]] = {}
    for posting, _, seen in kept:
        track = track_of(posting)
        if not track:
            continue  # no longer your kind of role under today's rules
        item = (posting, track, seen)
        groups.setdefault((_same_company(item[0].company), _same_role(item[0].title)), []).append(item)
    merged = []
    for items in groups.values():
        items.sort(key=lambda i: i[0].posted, reverse=True)
        newest, track, _ = items[0]
        places = list(dict.fromkeys(p.location for p, _, _ in items if p.location))
        first = min(seen for _, _, seen in items)
        setups = {p.setup for p, _, _ in items}
        setup = next((s for s in ("remote", "hybrid", "onsite") if s in setups), "")  # the most open of them
        posting = newest.model_copy(update={"location": "; ".join(places), "setup": setup})
        merged.append((posting, track, first, sorted({p.system for p, _, _ in items})))
    return merged


NEW_DAYS = 2


def jobs(kept: list[tuple[Posting, str, str]], profile: Profile, today: date,
         found_by: dict[str, str] | None = None, h1b: dict[str, tuple[int, int | None]] | None = None,
         dismissed: set[str] | None = None, trending: dict | None = None) -> list[Job]:
    """The cards. `found_by` says how each discovered company was found, by name in lower case;
    `h1b` is the imported H-1B history by employer key (empty before any import);
    `trending` is trending_labels.current() (empty: no labels)."""
    trending = trending or {}
    weight = weights(kept, found_by or {}, today, h1b)
    cards = []
    for posting, track, first_seen, seen_on in _merge(kept):
        reason = hidden_reason(posting, today, profile.preferences.needs_sponsorship,
                               max_age_days=trending_labels.age_limit(posting.company, trending))
        hot = trending_labels.label(posting.company, trending)
        scored = fit(posting, track, profile)
        since = posting.posted or first_seen
        company = weight.get(posting.company.lower())
        filings, wage = (h1b or {}).get(employer_key(posting.company), (0, None)) if h1b else (None, None)
        cards.append(Job(
            id=posting.key, company=posting.company, role=posting.title, track=track,
            level="staff" if STAFF.search(posting.title) else "senior", location=posting.location,
            setup=posting.setup or "in person", posted_days=(today - date.fromisoformat(since)).days,
            seen_on=seen_on, fit="skip" if reason else scored.fit, score=0 if reason else scored.score,
            pay=posting.pay, skip_reason=reason, why=[] if reason else scored.why,
            gaps=[] if reason else scored.gaps, url=posting.url, shortened=seen_on == ["Adzuna"],
            company_score=company.score if company else 50, company_why=company.why if company else [],
            rank=0 if reason else rank(scored.score, company.score if company else 50),
            h1b_filings=filings, h1b_median=f"${wage:,}" if wage else None, first_seen=first_seen,
            new=(today - date.fromisoformat(first_seen)).days < NEW_DAYS, dismissed=posting.key in (dismissed or set()),
            trending=hot is not None, trending_why=hot.why if hot else "", trending_source=hot.source_url if hot else ""))

    # at one company, several fitting roles fold under the most recent, the better rank breaking ties (D44)
    shown = sorted((c for c in cards if c.fit in ("strong", "stretch")), key=lambda c: (c.posted_days, -c.rank))
    best: dict[tuple[str, str], Job] = {}
    for card in shown:
        key = (card.company, card.track)
        if key in best:
            best[key].similar += 1
            card.folded = True
        else:
            best[key] = card
    return cards
