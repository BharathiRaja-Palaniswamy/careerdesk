"""What the Jobs list asks about trending companies (its one call into Trending when building the list).

    current()                   the trending companies from the last finding (store.py), by name in lower case
    label(company, current)     that company's trending entry, or None
    age_limit(company, current) the posting-age rule for its roles: none for a trending company (a role on its own
                                board is open), else the Jobs list's usual limit (rules.POSTED_WITHIN_DAYS)
"""

from ..jobs.rules import POSTED_WITHIN_DAYS
from . import store
from .store import Company


def current() -> dict[str, Company]:
    return store.all()


def label(company: str, now: dict[str, Company]) -> Company | None:
    return now.get(company.lower())


def age_limit(company: str, now: dict[str, Company]) -> int | None:
    return None if company.lower() in now else POSTED_WITHIN_DAYS
