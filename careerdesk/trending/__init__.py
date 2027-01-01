"""Trending: companies tech people are talking about or that are hiring now, fed into your Jobs list (docs/PLAN.md D37).

Jobs calls in exactly two places:
    feed.py     refill(today): at the start of a Jobs Refresh; finds trending companies only when none of their
                roles is left open, adds their boards to the companies Jobs reads, keeps careers-page roles
    labels.py   current(), label(), age_limit(): when the Jobs list is built (the Trending label, why now)

    find.py     6 Tavily searches, then Claude's pick (pick.py), then each company's own source (sources.py)
    sources.py  its board by name, else its careers page (careers.py), read by Tavily Extract (tavily.py), then the
                board the page links or the roles Claude lists from it (page_roles.py)
    store.py    the trending companies from the last finding (group, what it builds, why now)
"""
