"""Hacker News "Ask HN: Who is hiring?": the monthly thread, used to discover companies.

Each top-level comment is one company's post. Posts are free text, so CareerDesk
doesn't try to read roles out of them. It takes the links to job boards it can
read properly (Greenhouse, Lever, Ashby) and adds those companies to discovery:
their own boards then give the real roles, with full descriptions and pay.

Read through hn.algolia.com, the search Hacker News itself links to: one call to find the
threads, then one per thread for the last MONTHS months (each whole thread at once).
"""

import html
import re

from .sources import Get

THREADS = "https://hn.algolia.com/api/v1/search_by_date?tags=story,author_whoishiring&hitsPerPage=12"
MONTHS = 3
BOARD_LINK = re.compile(r"(?:job-boards|boards)\.greenhouse\.io/([\w-]+)|jobs\.lever\.co/([\w-]+)|jobs\.ashbyhq\.com/([\w.%-]+)")
SYSTEMS = ("greenhouse", "lever", "ashby")


def _company(text: str) -> str:
    """The company's name: the first part of the post's first line, "Acme (YC S24) | Role | ...". """
    first = re.sub(r"<.*?>", " ", text).split("\n")[0]
    name = re.split(r"\s+[|–—-]\s+|\s*\|\s*|\s+\(|https?://", first)[0]
    return name.strip(" .,:")[:60]


def name_for(posted: str, board: str) -> str:
    """The company's name: the post's first words when they match the board's name ("Acme Robotics" for
    board "acme"), else the board's name made readable ("acme-robotics" -> "Acme Robotics"). A post can
    start with a person's name or a tagline, but a company's board name is always its own."""
    def letters(text: str) -> str:
        return "".join(re.findall(r"[a-z0-9]", text.lower()))
    if posted and letters(board)[:4] and letters(posted).startswith(letters(board)[:4]):
        return posted
    return " ".join(word.capitalize() for word in re.split(r"[-_.]+", board) if word)


def boards(get: Get) -> list[tuple[str, str, str]]:
    """(company, system, board) for every job board linked in the last MONTHS threads, newest first."""
    threads = [h for h in get(THREADS)["hits"] if "who is hiring" in h["title"].lower()][:MONTHS]
    found: dict[tuple[str, str], str] = {}
    for thread in threads:
        for post in get(f"https://hn.algolia.com/api/v1/items/{thread['objectID']}").get("children", []):
            text = html.unescape(post.get("text") or "")
            for link in BOARD_LINK.finditer(text):
                index = next(i for i, group in enumerate(link.groups()) if group)
                board = link.group(index + 1)
                found.setdefault((SYSTEMS[index], board), name_for(_company(text), board))
    return [(company, system, board) for (system, board), company in found.items()]
