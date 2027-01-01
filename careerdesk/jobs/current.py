"""Your Jobs list as it is right now, built in one place: the Jobs page, the Applications window
(review/window.py) and Trending (trending/feed.py) all read it from here.

    current(today)  every card (listing.jobs) with your rules, fit, H-1B history, dismissals and trending labels,
                    in the Jobs order (order.py)
"""

from datetime import date

from ..profile.store import load_profile
from ..trending import labels as trending_labels
from . import store
from .listing import Job, jobs
from .order import ordered


def current(today: date) -> list[Job]:
    found_by = {c["name"].lower(): c["found_by"] for c in store.discovered()}
    h1b, _ = store.h1b()
    return ordered(jobs(store.postings(), load_profile(), today, found_by, h1b, store.dismissed(), trending_labels.current()))
