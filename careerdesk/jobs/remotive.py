"""Remotive: remote software jobs, from its free public API (remotive.com/remote-jobs/api).

Its rules, which CareerDesk keeps to:
  - "max. 4 times a day": at most one fetch per refresh, and none once 4 were made today
    (counted in the database, so restarting the app doesn't reset it)
  - link back to the job's page on Remotive and name Remotive as the source: each card's
    link is Remotive's page, and it says "via Remotive"
  - don't republish its jobs elsewhere: CareerDesk only shows them to you
Only roles open to people in the US are kept. Jobs reach the API 24 hours after Remotive posts them.
"""

import re

from . import store
from .model import Posting
from .sources import Get, _day
from .text import pay_range, plain

URL = "https://remotive.com/api/remote-jobs?category=software-dev"
MAX_A_DAY = 4
US_OK = {"usa", "us", "u.s.", "united states", "americas", "north america", "worldwide", "anywhere"}


def open_to_us(where: str) -> bool:
    """ "USA", "USA, Canada", "Americas", "Worldwide" yes; "Europe", "UK only" no; blank yes."""
    places = {p.strip() for p in re.split(r",|/|;|\bor\b|\band\b", where.lower()) if p.strip()}
    return not places or bool(places & US_OK) or "only" not in where.lower() and any(p in US_OK for p in where.lower().split())


def jobs(get: Get, today: str) -> list[Posting] | None:
    """Remotive's remote software jobs open to the US; None when today's 4 fetches are used."""
    if store.calls_on("remotive", today) >= MAX_A_DAY:
        return None
    store.add_call("remotive", today)
    found = []
    for job in get(URL).get("jobs", []):
        if not open_to_us(job.get("candidate_required_location") or ""):
            continue
        text = plain(job.get("description") or "")
        found.append(Posting(
            key=f"remotive:{job['id']}", system="Remotive", company=job.get("company_name") or "", title=job["title"],
            location=f"Remote ({job.get('candidate_required_location') or 'anywhere'})", setup="remote", country="US",
            url=job["url"], posted=_day(job.get("publication_date")), description=text,
            pay=pay_range(job.get("salary") or "") or pay_range(text)))
    return [p for p in found if p.company]
