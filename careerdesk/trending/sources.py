"""Each trending company's own source of roles: never a job site.

    own_sources(companies, problems)  {company: Source}, tried in this order:
        1. a Greenhouse, Lever or Ashby board under its name (jobs/discover.probe; free)
        2. else its careers page (careers.find_page: 1 Tavily search each), all pages read with one Tavily Extract
           (1 credit per 5): the board the page (or its link) points to; otherwise the roles Claude lists from the
           page (page_roles.py, one call for all pages)
A company with no source is left out. A source that fails is said in `problems`; it never stops the rest.
"""

from concurrent.futures import ThreadPoolExecutor

from pydantic import BaseModel

from ..claude import client
from ..jobs import guard
from ..jobs.discover import probe
from ..jobs.fetch import get_json
from ..jobs.model import Posting
from . import tavily
from .careers import board_link, find_page
from .page_roles import roles_on_pages

AT_ONCE = 4
REQUESTS_PER_COMPANY = 6  # probe: at most 2 board names x 3 systems


class Source(BaseModel):
    system: str = ""  # "greenhouse", "lever" or "ashby" when it has a board
    board: str = ""
    page_roles: list[Posting] = []  # read from its careers page when it has no board


def _page(name: str, problems: list[str]) -> str:
    try:
        return find_page(name)
    except tavily.Unavailable as reason:
        problems.append(f"Couldn't look for {name}'s careers page: {reason}")
        return ""


def own_sources(companies: list[str], problems: list[str]) -> dict[str, Source]:
    get = guard.Budget(get_json, len(companies) * REQUESTS_PER_COMPANY)
    with ThreadPoolExecutor(AT_ONCE) as pool:
        boards = dict(zip(companies, pool.map(lambda name: probe(name, get), companies)))
    found = {name: Source(system=b[0], board=b[1]) for name, b in boards.items() if b}
    missing = [name for name in companies if name not in found]
    with ThreadPoolExecutor(AT_ONCE) as pool:
        pages = {name: url for name, url in zip(missing, pool.map(lambda n: _page(n, problems), missing)) if url}
    try:
        texts = tavily.extract([url for url in pages.values() if not board_link(url)])
    except tavily.Unavailable as reason:
        problems.append(f"Couldn't read the careers pages: {reason}")
        texts = {}
    to_read = {}
    for name, url in pages.items():
        linked = board_link(url) or board_link(texts.get(url, ""))
        if linked:
            found[name] = Source(system=linked[0], board=linked[1])
        elif texts.get(url):
            to_read[name] = (url, texts[url])
    try:
        for name, roles in roles_on_pages(to_read).items():
            found[name] = Source(page_roles=roles)
    except client.Unavailable as reason:
        problems.append(f"Couldn't read the careers pages' roles: {reason}")
    return found
