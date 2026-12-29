"""The interview process, as the posting itself describes it (many do: "Our interview process").

Two ways it is found, in the posting's own words:
    a section   a heading like "Interview process", "Our hiring process" or "What to expect",
                and the lines under it, up to the next heading or MAX_LINES lines
    sentences   otherwise, sentences that mention interviews together with a stage word
                (phone screen, technical, onsite, take-home, system design...), at most MAX_SENTENCES
Nothing is added or reworded; when the posting says nothing, the list is empty and the job's popup says so.
Other candidates' experiences live on sites CareerDesk doesn't read: the popup links to them.
"""

import re

HEADING = re.compile(r"^\W*(our |the )?(interview(ing)? (process|stages|loop)|hiring process|recruiting process|"
                     r"what to expect|application process|the process)\b", re.I)
STAGE = re.compile(r"\b(phone screen|recruiter (call|screen)|technical (screen|interview)|coding (interview|exercise)|"
                   r"take[- ]home|onsite|on-site|virtual onsite|system design|pair(ing)? (session|programming)|"
                   r"hiring manager|final round|panel|work trial|presentation)\b", re.I)
MAX_LINES = 10
MAX_SENTENCES = 4


def _looks_like_heading(line: str) -> bool:
    return len(line) < 60 and not line.endswith((".", ",", ";")) and line[:1].isupper()


def process(posting: str) -> list[str]:
    """The posting's own lines about its interview process, or [] when it says nothing."""
    lines = [line.strip(" •-*\t") for line in posting.splitlines()]
    for index, line in enumerate(lines):
        if HEADING.search(line) and len(line) < 80:
            found = []
            for following in lines[index + 1:]:
                if not following:
                    continue
                stage = STAGE.search(following) or re.search(r"interview|screen|round", following, re.I)
                if found and _looks_like_heading(following) and not stage:  # a new section: the process ended
                    break
                found.append(following)
                if len(found) >= MAX_LINES:
                    break
            if found:
                return found
    sentences = re.split(r"(?<=[.!?])\s+", " ".join(l for l in lines if l))
    picked = [s for s in sentences if re.search(r"interview", s, re.I) and STAGE.search(s)]
    return picked[:MAX_SENTENCES]
