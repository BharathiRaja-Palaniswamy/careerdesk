"""Claude lists the engineering roles on careers pages that don't link to a job board (one call for all pages).

    roles_on_pages(pages)  {company: [Posting]} from {company: (page url, page text)}

Code checks every role: its title must appear in that page's text (so a role can't be made up), and its link
is kept only when it appears on the page too, else the careers page itself. A page doesn't give a posting date or,
usually, a full description: those roles are marked "Careers page" and your sponsorship rule can't check them.
"""

import re

from ..claude import client
from ..jobs.model import Posting
from .tavily import allowed

RULES = """You read company careers pages and list their open engineering roles (software, frontend, full stack,
AI, forward deployed, product engineering...). Only roles written on the page: copy each title exactly as written,
its location as written ("" if not shown), and its link if the page shows one ("" otherwise). Skip anything that
isn't an open role. A page with no roles gets an empty list."""

TOOL = {"name": "list_roles", "description": "The engineering roles on each page.",
        "input_schema": {"type": "object", "required": ["pages"], "properties": {"pages": {"type": "array", "items": {
            "type": "object", "required": ["company", "roles"], "properties": {
                "company": {"type": "string"}, "roles": {"type": "array", "items": {
                    "type": "object", "required": ["title", "location", "link"], "properties": {
                        "title": {"type": "string"}, "location": {"type": "string"}, "link": {"type": "string"}}}}}}}}}}


def _plain(text: str) -> str:
    return re.sub(r"\s+", " ", text).lower()


def roles_on_pages(pages: dict[str, tuple[str, str]]) -> dict[str, list[Posting]]:
    """Raises client.Unavailable (Claude off, the cap)."""
    if not pages:
        return {}
    listed = "\n\n".join(f"=== {company} ({url}) ===\n{text}" for company, (url, text) in pages.items())
    answer = client.ask("trending pages", RULES, "Read each page separately.", listed, TOOL, max_tokens=4000)
    found: dict[str, list[Posting]] = {}
    for page in answer.get("pages") or []:
        company = str(page.get("company") or "")
        if company not in pages:
            continue
        url, text = pages[company]
        plain = _plain(text)
        for role in page.get("roles") or []:
            title = str(role.get("title") or "").strip()[:150]
            if not title or _plain(title) not in plain:
                continue  # not on the page: never shown
            link = str(role.get("link") or "")
            link = link if link in text and allowed(link) else url
            found.setdefault(company, []).append(Posting(
                key=f"careers:{company.lower()}:{title.lower()}", system="Careers page", company=company, title=title,
                location=str(role.get("location") or "")[:150], setup="", url=link, posted="", description=""))
    return found
