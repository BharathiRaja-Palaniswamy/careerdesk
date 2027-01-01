"""Drafting a referral request to someone you know at the company.

Two drafts, both for you to edit and send yourself (CareerDesk never sends anything):

    note     a LinkedIn connection note, at most 300 characters (LinkedIn's limit): who you
             are, the role, the ask
    message  a longer message for someone you're already connected with, with one real line
             from your resume that fits the role, and an offer to send your resume

Claude writes them (claude_draft.py, D30), with 1 or 2 pointers from your experience that fit the posting and
one of your app links when one fits; code checks each. A draft Claude couldn't write, or that fails a check,
is the template instead: your current title and company and the first line of your resume version for the
role's track, with an opening that depends on how you know the person. `by` says which.
"""

from typing import Literal

from pydantic import BaseModel

from ..claude import client
from ..profile.model import Profile
from . import claude_draft
from ..profile.versions import version

NOTE_LIMIT = 300
Relation = Literal["connection", "worked", "studied", "met", "friend", "cold"]


class Draft(BaseModel):
    note: str
    message: str
    by: str = "code"  # "claude" when Claude wrote at least one of them


def _opening(relation: Relation, where: str) -> str:
    at = f" at {where}" if where else ""
    return {
        "worked": f"It's been a while since we worked together{at}. Hope you're doing well!",
        "studied": f"Hope all is well since our days{at}!",
        "met": f"It was great meeting you{at}.",
        "friend": "Hope you're doing well!",
        "connection": "Hope you're doing well!",  # connected on LinkedIn, nothing more said
        "cold": "I hope you don't mind me reaching out.",
    }[relation]


def _line(text: str) -> str:
    """A resume line inside a sentence: "Built a dashboard" -> "built a dashboard"; "LLM-powered ..." stays."""
    text = text.rstrip(".")
    acronym = len(text) > 1 and text[1].isupper()
    return text if not text or acronym else text[0].lower() + text[1:]


def draft(profile: Profile, track: str, role: str, company: str, name: str, relation: Relation, where: str,
          posting: str = "") -> Draft:
    """Claude's drafts where they pass the checks, the template for the rest."""
    plain = template(profile, track, role, company, name, relation, where)
    try:
        written = claude_draft.write(profile, role, company, name, relation, where, posting or role)
    except client.Unavailable:
        return plain
    return Draft(note=written.get("note", plain.note), message=written.get("message", plain.message),
                 by="claude" if written else "code")


def template(profile: Profile, track: str, role: str, company: str, name: str, relation: Relation, where: str) -> Draft:
    first = name.split()[0] if name.split() else "there"
    now = profile.jobs[0]
    you = f"I'm a {now.title} at {now.company}"
    ask = "Would you be open to referring me?" if relation != "cold" else "Would you be open to a quick chat, or to referring me?"

    note = f"Hi {first}! {_opening(relation, where)} I saw the {role} role at {company}. {you}. {ask}"
    if len(note) > NOTE_LIMIT:  # the opening is the part that can go
        note = f"Hi {first}! I saw the {role} role at {company}. {you}. {ask}"
    note = note[:NOTE_LIMIT]

    lead = version(profile, track).jobs[0].bullets[0].text  # the first line of the right resume version
    message = (f"Hi {first},\n\n{_opening(relation, where)} I came across the {role} opening at {company} and I'm "
               f"really interested. {you}, where I {_line(lead)}.\n\n{ask} I'm happy to send my resume and a few lines "
               f"on why I'm a fit, to make it easy for you.\n\nThank you!\n{profile.name.split()[0]}")
    return Draft(note=note, message=message)
