"""What the Jobs Refresh asks of Trending (its one call into Trending): refill(today), at the start of a Refresh.

    open_roles(today)  trending roles still open on your Jobs list: shown (they pass your rules), not dismissed,
                       not in the review queue, not applied
    refill(today)      only when open_roles is 0: find trending companies (find.py; about 12 Tavily credits and
                       one or two Claude calls), save them (labels), add each one's board to the companies Jobs
                       reads ("Found by: Trending"), and keep careers-page roles as the "trending" source
Returns a short report for the Refresh. Without TAVILY_API_KEY, Trending is off (not a failure). A Tavily or
Claude problem is reported, never raised: the Refresh goes on.
"""

from datetime import date

from ..apply import store as applications
from ..claude import client
from ..config import setting
from ..jobs import store as jobs_store
from ..jobs.current import current
from ..jobs.rules import track
from ..profile.store import load_profile
from ..review import queue
from . import store, tavily
from .find import find

FOUND_BY = "Trending"
SOURCE = "trending"


def open_roles(today: date) -> int:
    taken = {e.job.job_id for e in queue.entries()} | {a.job_id for a in applications.all_applications()}
    return sum(1 for j in current(today) if j.trending and j.fit in ("strong", "stretch") and not j.dismissed and j.id not in taken)


def refill(today: date) -> dict:
    if not setting("TAVILY_API_KEY"):
        return {"ran": False, "off": True, "problems": []}  # off, like Adzuna without its key: not a failure
    still_open = open_roles(today)
    if still_open:
        return {"ran": False, "open": still_open, "problems": []}
    day, problems = today.isoformat(), []
    try:
        found = find(load_profile(), problems)
    except (tavily.Unavailable, client.Unavailable) as reason:
        return {"ran": False, "open": 0, "problems": [f"Trending: {reason}"]}
    known = jobs_store.known_companies()["boards"]
    added, page_roles = 0, []
    for pick, source in found:
        if source.board and (source.system, source.board.lower()) not in known:
            jobs_store.add_company(pick.name, source.system, source.board, FOUND_BY, day)
            added += 1
        page_roles += [(p, kind) for p in source.page_roles if (kind := track(p))]
    jobs_store.replace_source(SOURCE, page_roles, day)
    store.replace([store.Company(name=p.name, group=p.group, focus=p.focus, why=p.why,
                                 source_url=p.sources[0].url if p.sources else "", found_on=day) for p, _ in found])
    return {"ran": True, "companies": len(found), "boards_added": added, "page_roles": len(page_roles),
            "problems": problems}
