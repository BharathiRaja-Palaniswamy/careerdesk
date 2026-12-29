"""A job you bring yourself, as a Posting: a link to a company's job board, or the post's text.

Used by the assistant's referral skill and by Add a posting, so both read jobs the same way:
a Greenhouse, Lever or Ashby link (or one embedded in a company's careers page) is read through
its public API (referral/link.py); a LinkedIn link is never opened; anything else must be text.
"""

from ..referral.link import Unreadable, from_link, only_link
from ..referral.read import from_text
from .fetch import get_json
from .model import Posting
from .sources import Get

MIN_TEXT = 40


def resolve(text: str, get: Get = get_json) -> tuple[Posting, str]:
    """(the posting, the link it came from or ""). Raises Unreadable with what to do instead."""
    link = only_link(text)
    if link:
        return from_link(link, get), link
    if len(text.strip()) < MIN_TEXT:
        raise Unreadable("That's too short to be a job post. Paste the whole post, or a job link.")
    return from_text(text), ""
