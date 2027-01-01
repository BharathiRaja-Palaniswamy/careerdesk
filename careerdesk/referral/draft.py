"""Drafting a referral request to someone at the company (D30), for you to edit and send yourself.

Every contact is treated as a LinkedIn connection. Two drafts, the same shape, warm and short:
    greeting · a one-line intro (your current title and company) · you're interested in this role at the
    company · how your experience fits, in at most two high-level sentences (no resume lines or metrics) ·
    an easy ask · thanks
    note     a connection note of at most NOTE_LIMIT characters (LinkedIn's limit), for someone you're not
             connected with yet
    message  about 50 to 100 words, for someone you're connected with

Claude writes them (claude_draft.py), with the fit from your experience that suits the posting and one of your
app links when one fits; code checks each. A draft Claude couldn't write, or that fails a check, is the template:
your current title and company, and a high-level line on what you've been building. `by` says which.
"""

from pydantic import BaseModel

from ..claude import client
from ..profile.facts import facts
from ..profile.model import TRACK_NAMES, Profile
from . import claude_draft

NOTE_LIMIT = 300


class Draft(BaseModel):
    note: str
    message: str
    by: str = "code"  # "claude" when Claude wrote at least one of them


def draft(profile: Profile, track: str, role: str, company: str, name: str, posting: str = "") -> Draft:
    """Claude's drafts where they pass the checks, the template for the rest."""
    plain = template(profile, track, role, company, name)
    try:
        written = claude_draft.write(profile, role, company, name, posting or role)
    except client.Unavailable:
        return plain
    return Draft(note=written.get("note", plain.note), message=written.get("message", plain.message),
                 by="claude" if written else "code")


def template(profile: Profile, track: str, role: str, company: str, name: str) -> Draft:
    first = name.split()[0] if name.split() else "there"
    now = profile.jobs[0]
    you = f"I'm a {now.title} at {now.company}"
    ask = "Would you be open to referring me?"
    note = f"Hi {first}, hope you're doing well! {you}, and I'm interested in the {role} role at {company}. {ask}"
    note = note[:NOTE_LIMIT]
    years = facts(profile).years
    kind = TRACK_NAMES.get(track, "product").lower()
    fit = (f"I've spent {years}+ years building customer-facing {kind} products" if years else
           f"I've been building customer-facing {kind} products")
    message = (f"Hi {first},\n\nHope you're doing well! {you}. I'm interested in the {role} role at {company}. "
               f"{fit}, and I'd love to bring that to the team.\n\n{ask} I'm happy to send my resume to make it "
               f"easy.\n\nThank you!\n{profile.name.split()[0]}")
    return Draft(note=note, message=message)
