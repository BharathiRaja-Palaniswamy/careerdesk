"""The Discord agent's tools: what Claude may ask for, and the code that does it (find_roles: find.py).

    find_roles(company, title?, place?)  the company's open roles that are your kind of work, from its
                                         own board (Greenhouse, Lever or Ashby), with your rules and fit
                                         applied by code. Each gets an id (m1, m2, ...) in this thread
    read_post(text)                      one job from a board link, or from a post's whole text (the
                                         same reader as Add a posting); a LinkedIn link is refused
    queue(ids)                           those matches into Applications, "From Discord request"; the review
                                         agent gets them ready

Claude only asks; this file runs each tool and answers in short plain text. Every read goes through
the safe fetcher (allowed job boards only, HTTPS, timeouts): nothing here can reach LinkedIn, apply
or send anything. Your profile is used here, by code, for the fit; it is never sent to Claude.
"""

from ..jobs import rules
from ..profile.store import load_profile
from ..referral.link import Unreadable
from ..referral.read import read
from ..review import agent as review_agent, queue as review
from ..jobs.brought import resolve
from . import matches
from .find import READ_ERRORS, find_roles, line
from .session import Session

MAX_QUEUED = 5  # jobs queued per message of yours

TOOLS = [
    {"name": "find_roles",
     "description": "Search one company's own job board for open roles that fit the user. Code applies the user's "
                    "rules (location, level, sponsorship) and fit score. Returns match ids to use with queue.",
     "input_schema": {"type": "object", "properties": {
         "company": {"type": "string", "description": "The company's name, as the user or the post wrote it."},
         "title": {"type": "string", "description": "A role title to look for; empty for any role of the user's kind."},
         "place": {"type": "string", "description": "A place the user asked for (\"remote\", \"SF\"); empty for any."},
         "include_rule_breakers": {"type": "boolean",
                                   "description": "True only when the user asks to see roles that break their rules too."}},
         "required": ["company"]}},
    {"name": "read_post",
     "description": "Read one job: a Greenhouse, Lever or Ashby link, or the post's whole text as the user shared it. "
                    "LinkedIn links can't be read. Returns a match id to use with queue.",
     "input_schema": {"type": "object", "properties": {"text": {"type": "string"}}, "required": ["text"]}},
    {"name": "queue",
     "description": f"Put matches into the user's Applications board to be made ready to apply (at most {MAX_QUEUED} per "
                    "message). Only ids that find_roles or read_post returned in this thread.",
     "input_schema": {"type": "object", "properties": {"ids": {"type": "array", "items": {"type": "string"}}},
                      "required": ["ids"]}},
]


def read_post(session: Session, text: str) -> str:
    try:
        posting, link = resolve(text, session.get)
    except Unreadable as reason:
        return str(reason)
    except READ_ERRORS:
        return "That job link couldn't be read. Ask the user to share the post's whole text instead."
    profile = load_profile()
    found = read("", link, profile, posting)
    rule = rules.hidden_reason(posting, session.today, profile.preferences.needs_sponsorship)
    match = matches.add(session.thread, posting, found.track, found.score, rule)
    kind = "" if found.yours else " (not one of the user's three tracks by its title)"
    return f"{posting.company or 'Company not given'}:{kind}\n{line(match)}"


def queue(session: Session, ids: list[str]) -> str:
    known = {m.id: m for m in matches.in_thread(session.thread)}
    said = []
    for wanted in ids:
        match = known.get(str(wanted))
        if not match:
            said.append(f"{wanted}: not a match from this thread; not queued")
            continue
        if session.queued >= MAX_QUEUED:
            said.append(f"{wanted}: not queued, {MAX_QUEUED} per message at most")
            continue
        p = match.posting
        job_id = p.key if p.key != "pasted" else f"discord-{session.thread}-{match.id}"
        before = review.get(job_id)
        review.add(review.Job(job_id=job_id, company=p.company, role=p.title, track=match.track, url=p.url,
                              location=p.location, score=match.score, description=f"{p.title}\n{p.description}",
                              source="discord"))
        match.job_id = job_id
        matches.save(match)
        session.queued += 1
        said.append(f"{wanted}: already in Applications" if before else f"{wanted}: queued; it will be made ready to apply")
    review_agent.wake()
    return "\n".join(said)


RUN = {"find_roles": find_roles, "read_post": read_post, "queue": queue}


def run(session: Session, name: str, given: dict) -> str:
    """Run the tool Claude asked for; a wrong name or input is answered, never raised."""
    tool = RUN.get(name)
    if not tool:
        return f"There is no tool named {name}."
    try:
        return tool(session, **{k: v for k, v in given.items() if k in tool.__code__.co_varnames})
    except TypeError:
        return f"{name} was called with the wrong inputs."
