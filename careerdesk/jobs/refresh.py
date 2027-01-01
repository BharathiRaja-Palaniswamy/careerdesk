"""One refresh: find the latest openings, discover companies, then read every company's board.

    1. search     Remotive (remote jobs) and Adzuna (only with your key): their roles of yours
    2. discover   companies linked from the last 3 months of HN "Who is hiring?", and the search
                  sources' companies whose names turn out to have a readable board (discover.py)
    3. boards     every company's own board: the starter list (data/companies.json, edit it freely)
                  plus the newest MAX_DISCOVERED discovered companies, so the list grows by itself

Bounded, so it can't run away (guard.py): one refresh at a time, not within two minutes of the
last, a fixed request budget, and no recursion: reading a board never discovers more companies.
A source that can't be read is reported by name and its old postings are kept, so one failure
never empties the list. Every source is free (catalog.py).
"""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from pathlib import Path

from pydantic import BaseModel

from ..trending import feed
from . import adzuna, guard, hn, remotive, store
from .discover import MAX_PROBES, discover
from .fetch import FetchError, get_json
from .rules import track
from .sources import READERS, Get

COMPANIES = Path(__file__).resolve().parents[2] / "data" / "companies.json"
AT_ONCE = 8  # boards read at the same time: quick, and gentle on each board
MAX_DISCOVERED = 300  # discovered companies read per refresh, newest first
OTHER_REQUESTS = 1 + hn.MONTHS + len(adzuna.SEARCHES) + 1 + MAX_PROBES * 6  # HN, Adzuna, Remotive, name probes
READ_ERRORS = (FetchError, KeyError, ValueError, TypeError)


class Company(BaseModel):
    name: str
    system: str  # "greenhouse", "lever" or "ashby"
    board: str  # the company's name on that system
    found_by: str = "Starter list"


def companies() -> list[Company]:
    """The starter list, then the newest discovered companies not already on it."""
    starter = [Company(**c) for c in json.loads(COMPANIES.read_text(encoding="utf-8"))]
    seen = {(c.system, c.board.lower()) for c in starter}
    extra = [Company(**{**c, "name": hn.name_for(c["name"], c["board"])}) if c["found_by"].startswith("HN") else Company(**c)
             for c in store.discovered() if (c["system"], c["board"].lower()) not in seen]  # HN names checked again
    return starter + extra[:MAX_DISCOVERED]


def _search(get: Get, day: str, failed: list[str]) -> tuple[list[str], dict]:
    """Remotive's and Adzuna's roles of yours, kept. Returns their companies' names, and counts for the report."""
    names, counts = [], {}
    for source, run in (("remotive", lambda: remotive.jobs(get, day)),
                        ("adzuna", lambda: adzuna.search(get) if all(adzuna.keys()) else None)):
        try:
            found = run()
        except READ_ERRORS as error:
            failed.append(f"{source.capitalize()}: {error or type(error).__name__}")
            continue
        if found is None:  # Adzuna without a key, or Remotive's 4 fetches for today used
            counts[source] = None
            if source == "adzuna":
                store.replace_source("adzuna", [], day)  # no key: Adzuna's data is cleared, as its terms ask
            continue
        yours = [(p, t) for p in found if (t := track(p))]
        store.replace_source(source, yours, day)
        counts[source] = len(yours)
        names += [p.company for p, _ in yours]
    return names, counts


def _hn(get: Get, failed: list[str]) -> list[tuple[str, str, str]]:
    try:
        return hn.boards(get)
    except READ_ERRORS as error:
        failed.append(f"HN Who is hiring: {error or type(error).__name__}")
        return []


def refresh(get: Get = get_json, today: date | None = None) -> dict:
    """Run every step once; returns what happened, which is also saved for the Jobs screen.
    Raises guard.Busy when a refresh is running or ran moments ago."""
    guard.start()
    try:
        return _refresh(get, today)
    finally:
        guard.finish()


def _refresh(get: Get, today: date | None) -> dict:
    day = (today or date.today()).isoformat()
    trending = feed.refill(date.fromisoformat(day))  # finds trending companies only when none is left (D37)
    budget = guard.Budget(get, len(companies()) + OTHER_REQUESTS)
    failed: list[str] = []
    names, counts = _search(budget, day, failed)
    starter = {c.name.lower() for c in companies()}
    added = discover(_hn(budget, failed), [n for n in names if n.lower() not in starter], budget, day)

    def one(company: Company):
        try:
            postings = READERS[company.system](company.name, company.board, budget)
        except READ_ERRORS as error:
            if company.found_by != "Starter list" and str(error).endswith(": 404"):
                store.retire_company(company.system, company.board)  # the board is gone: stop reading it
            return company.name, None, str(error) or type(error).__name__
        yours = [(p, t) for p in postings if (t := track(p))]
        store.replace_company(company.name, yours, day)
        return company.name, (len(postings), len(yours)), ""

    with ThreadPoolExecutor(AT_ONCE) as pool:
        results = list(pool.map(one, companies()))
    report = {
        "at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "companies": sum(1 for _, counts_, _ in results if counts_),
        "read": sum(c[0] for _, c, _ in results if c),
        "kept": sum(c[1] for _, c, _ in results if c),
        "remotive": counts.get("remotive"),  # None: today's 4 fetches already used
        "adzuna": counts.get("adzuna"),  # None: no key set
        "discovered": added,
        "requests": budget.used,
        "failed": failed + trending["problems"] + [f"{name}: {error}" for name, c, error in results if not c],
        "trending": {k: v for k, v in trending.items() if k != "problems"},
    }
    store.save_refresh(report)
    return report
