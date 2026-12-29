"""Reading a job post you pasted (usually from LinkedIn): the role, the company, and how well it fits.

CareerDesk never opens LinkedIn: its terms forbid automated reading. You copy the post's
text, and this works from that text alone. A link you give is only kept, so you can find
the post again; it is never fetched.

A LinkedIn post copied from the page usually starts like this:

    Senior Frontend Engineer
    Acme · San Francisco, CA (Hybrid) · 2 days ago · 87 applicants

so the first line is taken as the role and the line after it as the company and place.
You can correct both before anything is drafted.
"""

import re
from datetime import date
from urllib.parse import urlparse

from pydantic import BaseModel

from ..jobs.model import Posting
from ..jobs.rules import FRONTEND_WORDS, AI_WORDS, track
from ..jobs.score import fit
from ..profile.model import Profile

MAX_TEXT = 20000  # a long post is about 6,000 characters


class Read(BaseModel):
    role: str
    company: str
    location: str
    track: str  # "frontend", "fullstack" or "ai"
    yours: bool  # False when the role isn't your kind of work (it is still drafted for)
    score: int
    why: list[str]
    gaps: list[str]
    url: str  # the link you gave, when it is an https address; never fetched


def _lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


def from_text(text: str) -> Posting:
    """A posting from pasted text: the first line is the role, the next the company and place."""
    lines = _lines(text[:MAX_TEXT])
    role = lines[0][:120] if lines else ""
    second = re.split(r"\s+·\s+|\s+\|\s+", lines[1]) if len(lines) > 1 else [""]
    company, location = second[0][:80], (second[1][:80] if len(second) > 1 else "")
    return Posting(key="pasted", system="Pasted", company=company, title=role, location=location,
                   setup="remote" if "remote" in text.lower() else "hybrid" if "hybrid" in text.lower() else "",
                   url="", posted=date.today().isoformat(), description=text[:MAX_TEXT])


def read(text: str, url: str, profile: Profile, posting: Posting | None = None) -> Read:
    """What a post is and how it fits: from `posting` when a job link was read, else from the pasted text."""
    posting = posting or from_text(text)
    text, role, company, location = posting.description, posting.title, posting.company, posting.location
    kind = track(posting)
    yours = bool(kind)
    if not kind:  # not your kind by its title: still score it, as the track its words lean to
        kind = "ai" if len(AI_WORDS.findall(text)) > len(FRONTEND_WORDS.findall(text)) else "frontend"
    scored = fit(posting, kind, profile)
    link = (posting.url or url).strip()
    link = link if urlparse(link).scheme == "https" else ""
    return Read(role=role, company=company, location=location, track=kind, yours=yours, score=scored.score,
                why=scored.why, gaps=scored.gaps, url=link)
