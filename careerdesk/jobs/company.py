"""The company weight, 0 to 100: how promising a company is for you, apart from any one role.

    start            50
    hiring momentum  +2 for each role of yours it posted in the last 30 days (up to +20)
    AI-focused       +10 when 40% or more of its roles of yours are AI product roles
    on HN            +5 when it posted in this month's HN "Who is hiring?" (actively hiring)
    H-1B history     +15 with 10 or more certified H-1B filings for computer jobs last period,
                     +5 with 1 to 9, -15 with none (only once you've imported the file: h1b.py)
    layoffs          later: California WARN notices

The rank (70% the job's fit, 30% the company's weight) breaks ties when several roles at one company fold together
(the most recent is the card, D44); both numbers and their reasons are on every card. The list's order is in order.py (D38).
"""

from datetime import date

from pydantic import BaseModel

from .h1b import employer_key
from .model import Posting


class Weight(BaseModel):
    score: int
    why: list[str]


def weights(kept: list[tuple[Posting, str, str]], found_by: dict[str, str], today: date,
            h1b: dict[str, tuple[int, int | None]] | None = None) -> dict[str, Weight]:
    """Each company's weight, by company name in lower case."""
    roles: dict[str, list[tuple[Posting, str]]] = {}
    for posting, track, _ in kept:
        roles.setdefault(posting.company.lower(), []).append((posting, track))
    result = {}
    for company, items in roles.items():
        score, why = 50, []
        recent = sum(1 for p, _ in items if p.posted and (today - date.fromisoformat(p.posted)).days <= 30)
        if recent:
            score += min(20, 2 * recent)
            why.append(f"{recent} role{'s' if recent > 1 else ''} of your kind posted in 30 days")
        if sum(1 for _, t in items if t == "ai") >= 0.4 * len(items):
            score += 10
            why.append("AI-focused")
        if h1b:  # only once a file is imported: no data says nothing about a company
            filings = h1b.get(employer_key(items[0][0].company), (0, None))[0]
            if filings >= 10:
                score += 15
                why.append(f"Sponsors H-1B: {filings:,} filings for computer jobs")
            elif filings:
                score += 5
                why.append(f"Some H-1B history: {filings} filing{'s' if filings > 1 else ''}")
            else:
                score -= 15
                why.append("No H-1B filings on record")
        if found_by.get(company, "").startswith("HN"):
            score += 5
            why.append("On HN Who is hiring this month")
        result[company] = Weight(score=max(0, min(100, score)), why=why)
    return result


def rank(fit: int, weight: int) -> int:
    return round(0.7 * fit + 0.3 * weight)
