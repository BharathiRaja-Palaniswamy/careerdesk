"""Adzuna: a broad US job search, through its official API, with your own key.

Adzuna's terms (developer.adzuna.com/docs/terms_of_service) allow personal job
search, which this is, and ask three things that CareerDesk keeps to:
  - wherever its listings show, an "Adzuna" link of at least 116 × 23 px (jobcard.js)
  - no contacting the companies behind its data through the API's data
  - deleting its data if you stop using it (remove the key; the next refresh
    clears Adzuna's postings)
Only search words and your key are sent: never your resume or name. Adzuna gives
a shortened description, so its cards say to check sponsorship on the posting.

A refresh makes len(SEARCHES) calls: well inside the free tier (about 1,000 a month).
"""

from urllib.parse import urlencode

from ..config import setting
from .model import Posting
from .sources import Get, _day
from .text import plain

# (what to search, where): your three tracks, in the Bay Area and remote.
SEARCHES = [
    ("senior frontend engineer", "San Francisco Bay Area"), ("senior frontend engineer remote", ""),
    ("senior full stack engineer", "San Francisco Bay Area"), ("senior full stack engineer remote", ""),
    ("AI engineer", "San Francisco Bay Area"), ("AI engineer remote", ""),
    ("LLM engineer", ""), ("product engineer", "San Francisco Bay Area"),
]
MAX_DAYS_OLD = 14


def keys() -> tuple[str, str]:
    return setting("ADZUNA_APP_ID"), setting("ADZUNA_APP_KEY")


def search(get: Get) -> list[Posting]:
    """Every search's results, as Postings; none when no key is set."""
    app_id, app_key = keys()
    if not (app_id and app_key):
        return []
    found: dict[str, Posting] = {}
    for what, where in SEARCHES:
        query = {"app_id": app_id, "app_key": app_key, "what": what, "max_days_old": MAX_DAYS_OLD,
                 "results_per_page": 50, "content-type": "application/json"}
        if where:
            query["where"] = where
        for job in get(f"https://api.adzuna.com/v1/api/jobs/us/search/1?{urlencode(query)}").get("results", []):
            company = (job.get("company") or {}).get("display_name") or ""
            if not company or str(job.get("id")) in found:
                continue
            low, high = job.get("salary_min"), job.get("salary_max")
            # Adzuna marks salaries it estimated itself; only a salary from the ad is shown as pay.
            pay = f"${round(low):,} – ${round(high):,}" if low and high and str(job.get("salary_is_predicted")) == "0" else ""
            text = plain(job.get("description") or "")
            title = plain(job.get("title") or "")
            found[str(job["id"])] = Posting(
                key=f"adzuna:{job['id']}", system="Adzuna", company=company, title=title,
                location=(job.get("location") or {}).get("display_name") or "",
                setup="remote" if "remote" in f"{title} {text}".lower() else "", country="US",
                url=job.get("redirect_url") or "", posted=_day(job.get("created")), description=text, pay=pay)
    return list(found.values())
