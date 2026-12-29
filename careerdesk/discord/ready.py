"""Telling the thread when a job you queued from Discord is ready (or closed, or needs you).

Checked with every read of the channel (inbox.py): each queued match's job is looked up,
and a status not yet told is posted once in its thread. Written by code from the review queue's own data,
so it costs nothing and says only what the review agent found.
"""

from ..review import queue as review
from . import api, matches, store

TOLD = ("ready", "closed", "attention")


def message(entry: review.Entry) -> str:
    job = entry.job
    name = f"{job.role} at {job.company}"
    if entry.status == "closed":
        return f"{name} isn't open any more, so it was left out. Skip it in Applications."
    if entry.status == "attention":
        return f"{name} couldn't be made ready: {entry.problem} You can Try again from Applications."
    lines = [f"Ready: {name} (fit {job.score})."]
    if entry.worded_by == "claude" and entry.reworded:
        lines.append(f"Resume tailored: {len(entry.reworded)} lines reworded for the posting, all checked against your profile.")
    else:
        lines.append("Resume tailored: your lines, chosen and ordered for the posting.")
    if entry.gaps:
        lines.append(f"It asks for {', '.join(entry.gaps)}: not on your resume.")
    if entry.questions:
        lines.append("Answer before applying: " + "; ".join(entry.questions[:5]))
    lines.append("Apply from Applications on your laptop when you're ready.")
    return "\n".join(lines)


def tell(request: api.Call = api.call) -> int:
    """Post each new status once. Returns how many were posted."""
    posted = 0
    for match in matches.queued():
        entry = review.get(match.job_id)
        if not entry or entry.status not in TOLD or entry.status == match.told:
            continue
        text = message(entry)
        sent = api.send(match.thread, text, request)
        store.add_message(sent, match.thread, "careerdesk", text)
        match.told = entry.status
        matches.save(match)
        posted += 1
    return posted
