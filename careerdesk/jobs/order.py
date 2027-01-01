"""The order of your Jobs list (docs/PLAN.md D38), in one place: the page shows roles in this order, and the
Applications board's Up next window picks from it.

    ordered(cards, starred)  trending roles first, then roles at starred companies, then Frontend roles, then the
                             rest; inside each group the newest first, then the better fit

`starred` is the set of starred company names in lower case. StarPlace is still a preview whose stars live only
in the browser, so the server passes none until StarPlace keeps them.
"""

from .listing import Job


def _key(card: Job, starred: set[str]) -> tuple:
    return (not card.trending, card.company.lower() not in starred, card.track != "frontend", card.posted_days, -card.score)


def ordered(cards: list[Job], starred: set[str] | None = None) -> list[Job]:
    stars = starred or set()
    return sorted(cards, key=lambda card: _key(card, stars))
