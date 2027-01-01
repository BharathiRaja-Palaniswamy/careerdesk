"""A company's own careers page, for a trending company without a Greenhouse, Lever or Ashby board under its name.

    find_page(company)      one Tavily search (1 credit): the first result on the company's own site that looks
                            like a careers page, or a job-board link; never a job site (JOB_SITES)
    board_link(text)        (system, board) when a page or link points at a Greenhouse, Lever or Ashby board

Job sites are never searched or used: YC's Work at a Startup, Built In, Glassdoor, Indeed, Wellfound and the like
forbid automated reading in their terms (LinkedIn is excluded by tavily.py for every search).
"""

import re
from urllib.parse import urlparse

from . import tavily

JOB_SITES = ["ycombinator.com", "workatastartup.com", "builtin.com", "builtinsf.com", "glassdoor.com", "indeed.com",
             "wellfound.com", "angel.co", "ziprecruiter.com", "levels.fyi", "teamblind.com", "dice.com", "monster.com",
             "simplyhired.com", "crunchbase.com", "pitchbook.com", "tracxn.com", "zoominfo.com", "otta.com",
             "welcometothejungle.com", "remoteok.com", "weworkremotely.com", "jobright.ai", "himalayas.app"]
BOARD_LINKS = [
    ("greenhouse", re.compile(r"https://(?:boards|job-boards)(?:\.eu)?\.greenhouse\.io/(?:embed/job_board\?for=)?([A-Za-z0-9_-]+)")),
    ("lever", re.compile(r"https://jobs\.lever\.co/([A-Za-z0-9_.-]+)")),
    ("ashby", re.compile(r"https://jobs\.ashbyhq\.com/([A-Za-z0-9_.-]+)")),
]
NOT_BOARDS = {"embed", "api", "job_board", "jobs", "careers", "search"}
CAREERS_PATH = re.compile(r"(careers?|jobs?|join|positions|openings|work-with-us|hiring)", re.I)


def board_link(text: str) -> tuple[str, str] | None:
    for system, pattern in BOARD_LINKS:
        for board in pattern.findall(text):
            if board.lower() not in NOT_BOARDS:
                return system, board
    return None


def _job_site(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return any(host == d or host.endswith("." + d) for d in JOB_SITES)


def find_page(company: str) -> str:
    """The company's careers page (or board) link, or "" when the search shows none."""
    for r in tavily.search(f"{company} careers jobs", max_results=5, exclude_domains=JOB_SITES):
        if _job_site(r.url):
            continue
        if board_link(r.url) or CAREERS_PATH.search(urlparse(r.url).path):
            return r.url
    return ""
