"""Finding more companies to read, so the list isn't only data/companies.json.

Two ways a company is discovered, and remembered (store.companies):
  - linked   an HN "Who is hiring?" post links straight to its job board
  - by name  a company that Adzuna shows a role of yours for: its name is tried as a board
             name on Greenhouse, Lever and Ashby (all public boards). A match is kept only
             when that board has jobs. A miss is remembered too, so it isn't tried again.
From the next refresh on, a discovered company's own board is read like any other.
"""

import re
from concurrent.futures import ThreadPoolExecutor

from . import store
from .fetch import FetchError
from .sources import READERS, Get

MAX_PROBES = 25  # names tried per refresh: 3 requests each, so a refresh stays quick


def board_names(company: str) -> list[str]:
    """How a company's name is usually written as a board name: "Scale AI, Inc." -> scaleai, scale-ai."""
    words = re.sub(r"\b(inc|llc|ltd|corp|corporation|co|company|technologies|labs)\b\.?", "", company.lower())
    words = re.findall(r"[a-z0-9]+", words)
    return list(dict.fromkeys(["".join(words), "-".join(words)])) if words else []


def probe(company: str, get: Get) -> tuple[str, str] | None:
    """(system, board) when one of the company's likely board names has jobs, else None."""
    for name in board_names(company):
        for system, read in READERS.items():
            try:
                if read(company, name, get):
                    return system, name
            except (FetchError, KeyError, ValueError, TypeError):
                continue
    return None


def discover(linked: list[tuple[str, str, str]], names: list[str], get: Get, today: str) -> int:
    """Remember new companies: boards linked from HN, and names probed (up to MAX_PROBES). Returns how many were added."""
    known = store.known_companies()
    added = 0
    for company, system, board in linked:
        if (system, board.lower()) not in known["boards"]:
            store.add_company(company, system, board, "HN Who is hiring", today)
            added += 1
    trying = [n for n in dict.fromkeys(names) if n.lower() not in known["names"]][:MAX_PROBES]
    with ThreadPoolExecutor(8) as pool:
        probed = list(pool.map(lambda name: probe(name, get), trying))
    for company, found in zip(trying, probed):
        if found and (found[0], found[1].lower()) not in known["boards"]:
            store.add_company(company, found[0], found[1], "Adzuna", today)
            added += 1
        elif not found:
            store.add_company(company, "", "", "Adzuna (no readable board)", today)  # remembered as a miss
    return added
