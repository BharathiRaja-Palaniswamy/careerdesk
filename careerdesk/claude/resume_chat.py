"""The resume chat with Claude: what you type, turned into the exact edits the app already knows.

    you type   "make my AI summary lead with agents, and mention the booking app"
    Claude     proposes edits in the fixed shape of profile/edits.py, through one tool (propose_edits)
    code       checks every edit: it must name real lines (edits.apply), and any text Claude wrote
               must claim nothing your profile and your message don't (truth.py); an edit that
               fails is left out, with the reason
    you        see each change in plain words, and press Apply (or Discard)

Claude only ever sees your profile and your message: not your answer bank, connections or anything else.
"""

from pydantic import TypeAdapter, ValidationError

from ..profile.edits import AddBullet, AddProject, Edit, EditError, RewordBullet, SetHeadline, SetSummary, apply
from ..profile.model import TRACK_NAMES, Profile
from ..profile.understand import Proposal
from . import client
from .truth import problems

RULES = """You edit a job seeker's resume profile through the propose_edits tool. You never write the resume directly.

Rules, all strict:
- Use only facts in the profile below or in the user's message. Never add a number, a percentage, a tool, a
  technology, an employer, a product, a title or a result that isn't there. Rephrasing is fine; inventing is not.
- To change an existing line, use reword_bullet or move_bullet, with `find` copied word for word from that line
  (a distinctive piece of 3 to 8 words that appears in only one line).
- set_summary sets one track's summary: "frontend", "fullstack" or "ai". Keep it to 1 or 2 sentences.
- add_bullet only with facts the user gave in their message; `company` is the job's company as written, or a
  project's name for a line about that project.
- add_project when the user tells you about an app or project they built: `name`, `about` (one short line in their
  words), and `link` when they give one. set_project_link to add or change a project's link. Links are copied
  exactly as the user wrote them and must start with https://.
- Make the fewest edits that do what the user asked. If the request needs facts you don't have, make no edit and
  say in `reply` what you'd need.
- `reply` is one or two plain sentences to the user about what you propose."""

TOOL = {
    "name": "propose_edits",
    "description": "Propose edits to the resume profile. Code checks them; the user reviews and applies them.",
    "input_schema": {
        "type": "object",
        "properties": {
            "reply": {"type": "string", "description": "One or two sentences to the user."},
            "edits": {"type": "array", "items": {"type": "object", "properties": {
                "kind": {"type": "string", "enum": ["set_summary", "set_headline", "add_bullet", "remove_bullet",
                                                    "reword_bullet", "move_bullet", "add_skill", "remove_skill",
                                                    "add_project", "set_project_link"]},
                "track": {"type": "string", "enum": ["frontend", "fullstack", "ai"]},
                "text": {"type": "string"}, "find": {"type": "string"},
                "company": {"type": "string"}, "name": {"type": "string"},
                "about": {"type": "string"}, "link": {"type": "string"}},
                "required": ["kind"]}},
        },
        "required": ["reply", "edits"],
    },
}
EDITS = TypeAdapter(list[Edit])


def profile_text(profile: Profile) -> str:
    """The profile as Claude reads it (and as truth.py checks against)."""
    parts = [f"Name: {profile.name}", f"Headline: {profile.headline}"]
    parts += [f"Summary ({TRACK_NAMES[t]}): {text}" for t, text in profile.summaries.items()]
    parts.append("Skills: " + ", ".join(s.name for s in profile.skills))
    for job in profile.jobs:
        parts.append(f"\n{job.title}, {job.company} ({job.start} to {job.end or 'now'}): {job.about}")
        parts += [f"- {b.text}" for b in job.bullets]
    for project in profile.projects:
        parts.append(f"\nProject {project.name}: {project.about}")
        parts += [f"- {b.text}" for b in project.bullets]
    parts += [f"Education: {e.degree}, {e.school} ({e.finished[:4]})" for e in profile.education]
    return "\n".join(parts)


def _wrote(edit) -> str:
    """The text Claude wrote in an edit (what truth.py must check), or ""."""
    if isinstance(edit, AddProject):
        return edit.about
    return edit.text if isinstance(edit, (SetSummary, SetHeadline, AddBullet, RewordBullet)) else ""


def understand(message: str, profile: Profile) -> Proposal:
    """Claude's proposal for `message`, with every edit checked. Raises client.Unavailable."""
    known = profile_text(profile)
    answer = client.ask("resume chat", RULES, f"The profile:\n{known}", message, TOOL)
    try:
        edits = EDITS.validate_python([{k: v for k, v in e.items() if v not in ("", None)} for e in answer.get("edits", [])])
    except ValidationError:
        return Proposal(reply="I couldn't turn that into a change. Try saying it another way.", edits=[], changes=[])

    kept, notes, source = [], [], f"{known}\n{message}"
    for edit in edits:
        issues = problems(_wrote(edit), source) if _wrote(edit) else []
        if issues:
            notes.append(f"Left out “{edit.describe()}”: {'; '.join(issues)}.")
            continue
        try:
            apply(profile, [*kept, edit])  # it must name real lines, in order with the others
        except EditError as reason:
            notes.append(f"Left out “{edit.describe()}”: {reason}")
            continue
        kept.append(edit)
    if kept:
        reply = " ".join([answer.get("reply", "").strip(), *notes]).strip()
    elif notes:  # everything was left out: say so plainly, not Claude's description of what it tried
        reply = " ".join(["I couldn't keep that change.", *notes, "Try asking again, or say which facts to use."])
    else:
        reply = answer.get("reply", "").strip() or "I didn't find a change to make. Try saying it another way."
    return Proposal(reply=reply, edits=kept, changes=[e.describe() for e in kept])
