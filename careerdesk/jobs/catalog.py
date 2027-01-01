"""Every source CareerDesk may read, in one place: what it is, its address, its limits and its cost.

fetch.py allows only these hosts, so a source missing from this list can't be read at all.
Each entry was checked against the source's own terms before it was added. Every one is free.
"""

from pydantic import BaseModel


class Source(BaseModel):
    name: str
    host: str
    what: str
    cost: str
    limits: str
    terms: str  # where its rules are written


SOURCES = [
    Source(name="Greenhouse", host="boards-api.greenhouse.io", what="Companies' own job boards (public API)",
           cost="Free, no key", limits="One request per company per refresh", terms="developers.greenhouse.io/job-board.html"),
    Source(name="Lever", host="api.lever.co", what="Companies' own job boards (public postings API)",
           cost="Free, no key", limits="One request per company per refresh", terms="github.com/lever/postings-api"),
    Source(name="Ashby", host="api.ashbyhq.com", what="Companies' own job boards (public job board API)",
           cost="Free, no key", limits="One request per company per refresh", terms="developers.ashbyhq.com"),
    Source(name="HN Who is hiring", host="hn.algolia.com", what="The last 3 monthly threads: companies' job board links",
           cost="Free, no key", limits="Up to 4 requests per refresh", terms="hn.algolia.com/api"),
    Source(name="Remotive", host="remotive.com", what="Remote software jobs",
           cost="Free, no key", limits="At most 4 fetches a day (their rule); 1 per refresh; credit Remotive and link to "
                                       "its job page; jobs are 24 hours delayed", terms="remotive.com/remote-jobs/api"),
    Source(name="Adzuna", host="api.adzuna.com", what="Broad US job search (off until you add a key)",
           cost="Free key, no card (about 1,000 calls a month)", limits="8 searches per refresh; credit Adzuna",
           terms="developer.adzuna.com/docs/terms_of_service"),
]
# Read from a file you download yourself (dol.gov refuses automated downloads), never fetched:
MANUAL = [
    Source(name="Department of Labor H-1B data", host="", what="LCA disclosure file: each employer's H-1B filings and wages",
           cost="Free", limits="You download it once a quarter and import it (careerdesk/jobs/h1b.py)",
           terms="dol.gov/agencies/eta/foreign-labor/performance"),
]
# Asked by their own clients, not by fetch.py (so they aren't in ALLOWED_HOSTS):
KEYED = [
    Source(name="Tavily", host="api.tavily.com", what="Search of news and tech talk, for Trending (careerdesk/trending/)",
           cost="Free plan: 1,000 credits a month, no card; a basic search is 1 credit", limits="6 searches per Refresh "
           "(only when you press it); LinkedIn excluded from every search", terms="tavily.com/terms"),
]
# Not used, and why: SerpAPI (Google is suing it over scraping), The Muse (refuses automated requests),
# LinkedIn, Glassdoor, Levels.fyi, Blind (their terms forbid automated reading), Workday sites (no public API).

ALLOWED_HOSTS = {s.host for s in SOURCES}
