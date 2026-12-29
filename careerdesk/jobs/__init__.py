"""Module 2, jobs: real postings from companies' own job boards, checked against your rules and scored.

    fetch.py    reading a board safely: allowed hosts only, HTTPS, timeouts, size caps
    sources.py  Greenhouse, Lever and Ashby boards, each turned into one Posting shape
    text.py     HTML to plain text; the pay range in a posting
    rules.py    is it your kind of role (track), and does it pass your rules (hidden_reason)
    score.py    the fit score and its reasons
    store.py    SQLite: kept postings and the last refresh
    refresh.py  read every company in data/companies.json
    listing.py  merge duplicates, check, score, fold similar roles: the cards
    routes.py   GET /api/jobs, POST /api/jobs/refresh
"""
