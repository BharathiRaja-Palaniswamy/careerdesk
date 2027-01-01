"""The resume generator's step 2 (D43): Claude's summary for a title, and a one-voice polish of your lines.
Both are checked against your profile (claude/truth.py); you accept them, and accepted lines update your profile
(polish_routes.py).

    title_summary(profile, title, lines)  a summary for the title, or Refused with why it couldn't be used
    polished(profile, lines, current)     [{"before", "after"}] for each line Claude changed that passes the
                                          checks, and notes for the ones that didn't; `current`: the lines of
                                          your current role (present tense), by their text
Both raise client.Unavailable when Claude can't be used.
"""

from ..claude import client
from ..claude.resume_chat import profile_text
from ..claude.truth import problems
from ..profile.model import Profile
from .rules import MAX_GROWTH, POLISH_RULES, POLISH_TOOL, SUMMARY_MAX_CHARS, SUMMARY_TOOL, TITLE_SUMMARY_RULES


class Refused(Exception):
    """Claude's text didn't pass a check, with the reason."""


def title_summary(profile: Profile, title: str, lines: list[str]) -> str:
    known = profile_text(profile)
    request = f"The title: {title}\nThe lines on this resume:\n" + "\n".join(f"- {line}" for line in lines)
    answer = client.ask("title summary", TITLE_SUMMARY_RULES, f"The profile:\n{known}", request, SUMMARY_TOOL, max_tokens=1500)
    text = str(answer.get("summary") or "").strip()
    wrong = problems(text, f"{known}\n{title}")
    if not text or wrong or len(text) > SUMMARY_MAX_CHARS:
        raise Refused(f"Claude's summary couldn't be used: {wrong[0] if wrong else 'it was empty or too long'}.")
    return text


def polished(profile: Profile, lines: list[str], current: set[str]) -> tuple[list[dict[str, str]], list[str]]:
    known = profile_text(profile)
    given = {f"l{n}": line for n, line in enumerate(dict.fromkeys(lines))}
    request = "The lines (marked current: the role they hold now, so present tense):\n" + "\n".join(
        f"{key}: {text}" + (" [current]" if text in current else "") for key, text in given.items())
    answer = client.ask("polish lines", POLISH_RULES, f"The profile:\n{known}", request, POLISH_TOOL, max_tokens=4000)
    changed, notes = [], []
    for item in answer.get("lines") or []:
        old, new = given.get(str(item.get("id"))), str(item.get("text") or "").strip()
        if old is None or not new or new == old:
            continue
        wrong = problems(new, known)
        if wrong or len(new) > len(old) * MAX_GROWTH + 10:
            notes.append(f"Kept “{old[:50]}…”: {wrong[0] if wrong else 'the new wording came out too long'}")
        else:
            changed.append({"before": old, "after": new})
    return changed, notes
