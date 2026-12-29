"""The job boards CareerDesk reads, one function each: a company's board in, Postings out.

    Greenhouse  GET boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true
    Lever       GET api.lever.co/v0/postings/{board}?mode=json
    Ashby       GET api.ashbyhq.com/posting-api/job-board/{board}?includeCompensation=true

All three are the companies' own public job boards, meant to be read this way.
`get` is passed in, so tests can hand in a board's JSON without the internet.
"""

from datetime import datetime, timezone
from typing import Callable

from .model import Posting
from .text import pay_range, plain

Get = Callable[[str], object]


def _day(moment: str | int | None) -> str:
    """ "2026-10-22T11:22:01-04:00", or milliseconds since 1970 (Lever), as "2026-10-22"."""
    if moment is None or moment == "":
        return ""
    if isinstance(moment, int):
        return datetime.fromtimestamp(moment / 1000, tz=timezone.utc).date().isoformat()
    return datetime.fromisoformat(moment.replace("Z", "+00:00")).date().isoformat()


def _setup(word: str) -> str:
    word = (word or "").lower().replace("-", "").replace(" ", "")
    return {"remote": "remote", "hybrid": "hybrid", "onsite": "onsite"}.get(word, "")


def greenhouse(company: str, board: str, get: Get) -> list[Posting]:
    jobs = get(f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true")["jobs"]
    postings = []
    for job in jobs:
        description = plain(job.get("content") or "")
        location = (job.get("location") or {}).get("name") or ""
        lower = location.lower()
        postings.append(Posting(
            key=f"greenhouse:{board}:{job['id']}", system="Greenhouse", company=company, title=job["title"],
            location=location, setup="remote" if "remote" in lower else "hybrid" if "hybrid" in lower else "",
            url=job["absolute_url"], posted=_day(job.get("first_published") or job.get("updated_at")),
            description=description, pay=pay_range(description)))
    return postings


def lever(company: str, board: str, get: Get) -> list[Posting]:
    postings = []
    for job in get(f"https://api.lever.co/v0/postings/{board}?mode=json"):
        categories = job.get("categories") or {}
        places = categories.get("allLocations") or [categories.get("location") or ""]
        description = "\n\n".join(filter(None, [job.get("descriptionPlain"), job.get("additionalPlain")]))
        salary = job.get("salaryRange") or {}
        pay = f"${salary['min']:,} – ${salary['max']:,}" if salary.get("min") and salary.get("max") else pay_range(description)
        postings.append(Posting(
            key=f"lever:{board}:{job['id']}", system="Lever", company=company, title=job["text"],
            location="; ".join(p for p in places if p), setup=_setup(job.get("workplaceType")),
            country=job.get("country") or "", url=job["hostedUrl"], posted=_day(job.get("createdAt")),
            description=description, pay=pay))
    return postings


def ashby(company: str, board: str, get: Get) -> list[Posting]:
    jobs = get(f"https://api.ashbyhq.com/posting-api/job-board/{board}?includeCompensation=true")["jobs"]
    postings = []
    for job in jobs:
        if job.get("isListed") is False:
            continue
        places = [job.get("location") or ""] + [s.get("location", "") for s in job.get("secondaryLocations") or []]
        description = job.get("descriptionPlain") or plain(job.get("descriptionHtml") or "")
        summary = (job.get("compensation") or {}).get("compensationTierSummary") or ""
        country = ((job.get("address") or {}).get("postalAddress") or {}).get("addressCountry") or ""
        postings.append(Posting(
            key=f"ashby:{board}:{job['id']}", system="Ashby", company=company, title=job["title"],
            location="; ".join(p for p in places if p),
            setup="remote" if job.get("isRemote") else _setup(job.get("workplaceType")),
            country=country, url=job["jobUrl"], posted=_day(job.get("publishedAt")),
            description=description, pay=pay_range(summary) or pay_range(description)))
    return postings


READERS = {"greenhouse": greenhouse, "lever": lever, "ashby": ashby}
