"""A job posting as CareerDesk keeps it, whichever board it came from.

Each source (sources.py) turns its board's own fields into this one shape, so
the rules, the score and the store never need to know where a job came from.
"""

from urllib.parse import urlparse

from pydantic import BaseModel, field_validator


class Posting(BaseModel):
    key: str  # "greenhouse:vercel:6231864004": the board, the company's board name, the job's own id
    system: str  # "Greenhouse", "Lever" or "Ashby"
    company: str
    title: str
    location: str  # as the board writes it; several places joined with "; "
    setup: str  # "remote", "hybrid", "onsite", or "" when the board doesn't say
    country: str = ""  # a country code when the board gives one ("US")
    url: str  # the posting on the company's own job board: where you apply (https only, else "")
    posted: str  # "YYYY-MM-DD", when it was first published
    description: str  # plain text, never HTML
    pay: str = ""  # "$180,000 – $230,000", from the board or the description; "" when neither says

    @field_validator("url")
    @classmethod
    def _https(cls, url: str) -> str:
        return https_only(url)


def https_only(url: str) -> str:
    """`url` when it is an https:// address, else "": a board's data never puts a "javascript:" or plain-http link
    in front of you (the page checks again before making it clickable)."""
    parts = urlparse(url or "")
    return url if parts.scheme == "https" and parts.hostname else ""
