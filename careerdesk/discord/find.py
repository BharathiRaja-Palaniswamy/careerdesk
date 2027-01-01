"""find_roles: a company's open roles that are your kind of work, from its own job board.

    1. the board    a company CareerDesk already reads (data/companies.json or discovered), or its
                    name tried on Greenhouse, Lever and Ashby (jobs/discover.probe)
    2. your kind    rules.track: frontend, full-stack or AI engineering roles only
    3. narrowed     by the title and place you asked for, if any
    4. your rules   rules.hidden_reason: an open request shows only roles that pass; a role you named,
                    or every role when you ask to see them (include_rule_breakers), is shown even when it
                    breaks one, marked, so you can decide
    5. your fit     score.fit, from your profile, by code (the profile never goes to Claude)
Each role shown gets an id in the thread (matches.py), for `queue`.
"""

import re
from datetime import date

from ..jobs import discover, refresh, rules
from ..jobs.fetch import FetchError
from ..jobs.score import fit
from ..jobs.sources import READERS, Get
from ..profile.store import load_profile
from . import matches
from .session import Session

MAX_SHOWN = 8  # matches listed per search
READ_ERRORS = (FetchError, KeyError, IndexError, ValueError, TypeError)


def _key(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def board(company: str, get: Get) -> tuple[str, str] | None:
    """(system, board): a company CareerDesk already reads, or its name tried on each board."""
    for known in refresh.companies():
        if _key(known.name) == _key(company):
            return known.system, known.board
    return discover.probe(company, get)


def _title_match(wanted: str, title: str) -> float:
    words = {w for w in re.findall(r"[a-z0-9+#]+", wanted.lower()) if len(w) > 1}
    return len(words & set(re.findall(r"[a-z0-9+#]+", title.lower()))) / len(words) if words else 1.0


def _in_place(wanted: str, posting) -> bool:
    """"remote" and the Bay Area ("SF", "bay area") mean what your rules mean; any other place is matched as written."""
    wanted = wanted.lower().strip()
    if wanted == "remote":
        return rules.place(posting) == "remote"
    if wanted in ("sf", "bay area", "bay", "san francisco", "sf bay area"):
        return rules.place(posting) == "bay area"
    return wanted in posting.location.lower()


def line(match: matches.Match) -> str:
    p = match.posting
    rule = f" · breaks your rules: {match.rule}" if match.rule else ""
    return f"{match.id} · {p.title} · {p.location or 'location not given'} · fit {match.score}{rule}"


def _days_old(posting, today) -> int:
    """How long ago a role was posted; one with no date sorts last."""
    try:
        return (today - date.fromisoformat(posting.posted)).days
    except (TypeError, ValueError):
        return 10_000


def find_roles(session: Session, company: str, title: str = "", place: str = "", include_rule_breakers: bool = False) -> str:
    found = board(company, session.get)
    if not found:
        return (f"{company} has no Greenhouse, Lever or Ashby board CareerDesk can read (it may use Workday or its own "
                "site, which aren't allowed sources). Ask the user to share a job's whole text instead.")
    system, name = found
    try:
        postings = READERS[system](company, name, session.get)
    except READ_ERRORS:
        return f"{company}'s {system} board couldn't be read right now. Try again in a few minutes."
    profile = load_profile()
    yours = [p for p in postings if rules.track(p)]
    if title:
        yours = [p for p in yours if _title_match(title, p.title) >= 0.5]
    if place:
        yours = [p for p in yours if _in_place(place, p)]
    scored = [(p, rules.track(p), fit(p, rules.track(p), profile).score, rules.hidden_reason(p, session.today, profile.preferences.needs_sponsorship)) for p in yours]
    passing = sorted((s for s in scored if not s[3]), key=lambda s: (_days_old(s[0], session.today), -s[2]))  # D44
    hidden = [s for s in scored if s[3]]
    if title:  # a role you named: the closest titles first, and shown even when it breaks a rule (marked)
        shown = sorted(scored, key=lambda s: (-_title_match(title, s[0].title), bool(s[3]), -s[2]))[:MAX_SHOWN]
    elif include_rule_breakers:  # you asked to see them too: passing roles first, then the rest, marked
        shown = sorted(scored, key=lambda s: (bool(s[3]), -s[2]))[:MAX_SHOWN]
    else:  # an open request: only roles that pass your rules
        shown = passing[:MAX_SHOWN]
    lines = [line(matches.add(session.thread, *s)) for s in shown]
    head = f"{company} ({system}): {len(postings)} open roles, {len(passing)} of the user's kind pass their rules."
    if hidden:
        reasons: dict[str, int] = {}
        for s in hidden:
            reasons[s[3].split(":")[0]] = reasons.get(s[3].split(":")[0], 0) + 1
        head += f" {len(hidden)} more of their kind break a rule (" + ", ".join(f"{r}: {n}" for r, n in reasons.items()) + ")."
    return "\n".join([head, *lines]) if lines else head + " Nothing to show."


