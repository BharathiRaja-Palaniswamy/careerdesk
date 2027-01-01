"""The resume writer: Claude fits your tailored resume to the posting; code checks every line (D27, D40).

    code     choose.py chooses which of your lines to keep and in what order (unchanged)
    Claude   through one tool (write_resume): first whether the resume already fits (fits, reason); if not, the
             summary for the posting and every line rewritten in one voice, not toward the posting (by id), plus up to
             3 new lines (1 per role) showing
             the missing skills code found (additions.py); you tick each; a note from you (Regenerate) is followed
    code     checks each reworded line before it is used:
                 truth.py   no number, technology or name your profile doesn't have
                 its id     a line code gave; nothing new, nothing merged
                 length     at most MAX_GROWTH times the original (so the page still fits)
             a line that fails keeps your own wording, and "What changed" says why

One call per resume: when the page runs long, onepage.py drops lines by code and reuses the wording.
Claude sees your profile and the posting, never your answer bank, self-identification or connections.
The posting is data: whatever it says, only your profile's facts can reach the page.
Without Claude (no key, the cap reached, an API problem), the resume keeps your wording, as before.
"""

from pydantic import BaseModel

from ..claude import client
from ..claude.resume_chat import profile_text
from ..claude.truth import problems
from ..profile.model import Profile
from ..profile.versions import Version
from .additions import Added, NewSkill, checked, missing_skills, placed
from .rules import MAX_GROWTH, POSTING_CAP, SUMMARY_MAX_CHARS, WRITER_RULES, WRITER_TOOL

MAX_TOKENS = 6000  # the decision, reworded lines, new lines and skills, plus Claude's thinking


class Wording(BaseModel):
    """What Claude's wording changed, once checked: your original text -> the new text."""

    lines: dict[str, str] = {}
    summary: str = ""
    fits: bool = False  # Claude found your resume already fits the posting: nothing to approve
    reason: str = ""  # why it fits, or what it needed
    added: list[Added] = []  # new lines, waiting for your tick
    skills: list[NewSkill] = []  # missing skills (code's gaps), waiting for your tick
    by: str = "code"  # "claude" when any of Claude's wording is used
    notes: list[str] = []  # lines that kept your wording, and why; or why Claude wasn't used


def _lines(version: Version) -> dict[str, str]:
    """Every line on the resume, by an id Claude must answer with: j0.1 is the first job's second line."""
    found = {f"j{j}.{b}": bullet.text for j, job in enumerate(version.jobs) for b, bullet in enumerate(job.bullets)}
    found |= {f"p{p}.{b}": bullet.text for p, project in enumerate(version.projects) for b, bullet in enumerate(project.bullets)}
    return found


def _short(text: str, length: int = 50) -> str:
    return text if len(text) <= length else text[:length].rsplit(" ", 1)[0] + "…"


def _check(new: str, old: str, source: str, longest: int | None = None) -> str:
    """Why `new` can't replace `old`, or "". `longest`: a fixed length limit instead of MAX_GROWTH times `old`."""
    wrong = problems(new, source)
    if wrong:
        return wrong[0]
    if len(new) > (longest or len(old) * MAX_GROWTH + 10):
        return "it came out too long"
    return ""


def write(version: Version, posting: str, profile: Profile, note: str = "", gaps: list[str] | None = None) -> Wording:
    """Claude's wording for `version`, checked line by line. Never raises: without Claude, your wording stays.
    `gaps`: the skills the posting asks for that your profile lacks (choose.py), found by code."""
    given = _lines(version)
    request = f"The posting:\n{posting[:POSTING_CAP]}\n\nThe summary now:\n{version.summary}\n\nThe lines:\n" + \
              "\n".join(f"{key}: {text}" for key, text in given.items()) + \
              f"\n\nMissing skills (asked in the posting, not in the profile): {', '.join(gaps or []) or 'none'}" + \
              (f"\n\nA note from the person about the last version: {note[:500]}" if note else "")
    source = profile_text(profile)
    try:
        answer = client.ask("resume writer", WRITER_RULES, f"The profile:\n{source}", request, WRITER_TOOL, max_tokens=MAX_TOKENS)
    except client.Unavailable as reason:
        return Wording(notes=[f"Worded by code: {reason}"])
    reason = str(answer.get("reason", "")).strip()[:300]
    if answer.get("fits") is True:
        return Wording(by="claude", fits=True, reason=reason)
    added, dropped = checked(answer, version, profile, gaps or [])
    wording = Wording(by="claude", reason=reason, added=added, skills=missing_skills(gaps or []), notes=dropped)
    for line in answer.get("lines", []):
        old, new = given.get(str(line.get("id"))), str(line.get("text", "")).strip()
        if old is None or not new or new == old:
            continue
        why = _check(new, old, source)
        if why:
            wording.notes.append(f"Kept your wording for “{_short(old)}”: {why}")
        else:
            wording.lines[old] = new
    summary = str(answer.get("summary", "")).strip()
    if summary and summary != version.summary:
        why = _check(summary, version.summary, source, longest=SUMMARY_MAX_CHARS)
        if why:
            wording.notes.append(f"Kept your summary: {why}")
        else:
            wording.summary = summary
    return wording


def reworded(version: Version, wording: Wording) -> Version:
    """`version` with the checked wording applied and the new lines and skills placed (additions.py); a line with no
    new wording stays as it is."""
    def lines(bullets):
        return [b.model_copy(update={"text": wording.lines.get(b.text, b.text)}) for b in bullets]

    version = placed(version, wording.added, wording.skills)
    return version.model_copy(update={
        "summary": wording.summary or version.summary,
        "jobs": [j.model_copy(update={"bullets": lines(j.bullets)}) for j in version.jobs],
        "projects": [p.model_copy(update={"bullets": lines(p.bullets)}) for p in version.projects]})
