"""Turning what you type in the resume chat into proposed edits (edits.py).

MOCK, until a model is approved: this reads a few plain commands with patterns.
The real version is one model call that fills the same Proposal shape; the rest
of the chat (showing the changes, Apply, versions) stays as it is.

    summary for ai: <text>          set a track's summary (frontend, fullstack or ai)
    headline: <text>
    add to <company>: <text>        a new line under that job or project
    reword "<piece>" to: <text>
    move "<piece>" to top
    remove "<piece>"
    add skill <name> · remove skill <name>
"""

import re

from pydantic import BaseModel

from .edits import (AddBullet, AddProject, AddSkill, Edit, MoveBullet, RemoveBullet, RemoveSkill, RewordBullet,
                    SetHeadline, SetProjectLink, SetSummary)

TRACK_WORDS = {"frontend": "frontend", "front end": "frontend", "fullstack": "fullstack", "full-stack": "fullstack",
               "full stack": "fullstack", "ai": "ai", "ai product": "ai"}

HELP = ("In this mock I understand: “summary for ai: …”, “headline: …”, “add to Northwind: …”, "
        "“reword \"piece of a line\" to: …”, “move \"piece\" to top”, “remove \"piece\"”, "
        "“add skill …”, “remove skill …”, “add project Name: what it is https://…”, “link Name: https://…”.")


class Proposal(BaseModel):
    reply: str
    edits: list[Edit]
    changes: list[str]  # each edit in plain words, for you to check before Apply


def _proposal(edits: list) -> Proposal:
    reply = "Here's the change. Check it, then Apply." if edits else HELP
    return Proposal(reply=reply, edits=edits, changes=[e.describe() for e in edits])


def understand(message: str) -> Proposal:
    text = message.strip()
    patterns = [
        (r"(?i)^summary for ([\w -]+?)\s*:\s*(.+)$",
         lambda m: [SetSummary(track=TRACK_WORDS[m[1].lower()], text=m[2])] if m[1].lower() in TRACK_WORDS else []),
        (r"(?i)^headline\s*:\s*(.+)$", lambda m: [SetHeadline(text=m[1])]),
        (r"(?i)^add project ([^:]+):\s*(.+?)\s*(https://\S+)?$",
         lambda m: [AddProject(name=m[1].strip(), about=m[2].strip(), link=m[3] or "")]),
        (r"(?i)^link ([^:]+):\s*(https://\S+)$", lambda m: [SetProjectLink(name=m[1].strip(), link=m[2])]),
        (r"(?i)^add to ([^:]+):\s*(.+)$", lambda m: [AddBullet(company=m[1].strip(), text=m[2])]),
        (r"(?i)^reword \"(.+?)\" to\s*:\s*(.+)$", lambda m: [RewordBullet(find=m[1], text=m[2])]),
        (r"(?i)^move \"(.+?)\" to (the )?top$", lambda m: [MoveBullet(find=m[1])]),
        (r"(?i)^remove \"(.+?)\"$", lambda m: [RemoveBullet(find=m[1])]),
        (r"(?i)^add skill (.+)$", lambda m: [AddSkill(name=m[1].strip())]),
        (r"(?i)^remove skill (.+)$", lambda m: [RemoveSkill(name=m[1].strip())]),
    ]
    for pattern, make in patterns:
        found = re.match(pattern, text)
        if found:
            return _proposal(make(found))
    return _proposal([])
