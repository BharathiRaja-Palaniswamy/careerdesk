"""Approving a customized resume (docs/PLAN.md D40, D42), after the review agent leaves a job in "approve".

    approve(job_id, lines, skills)  you tick which new lines (by position) and missing skills you really have; None
                                    means all. Anything unticked comes off the resume, rebuilt by code from the
                                    stored wording (agent.rebuild_resume, no Claude call). The ticked lines go into
                                    your profile under their job and the ticked skills into your skills
                                    (profile/edits.py: the same edits the resume chat uses); the job is Ready
    regenerate(job_id, note)        Claude writes the resume again, following `note`; only the resume step runs
                                    again; at most MAX_REGENERATIONS times per job
Both raise Refused with the reason when they can't be done.
"""

from ..apply import folders
from ..profile import edits
from ..profile.store import load_profile, save_profile
from ..resume.additions import Added, NewSkill
from ..resume.writer import Wording
from . import agent, queue, reach

MAX_REGENERATIONS = 3


class Refused(Exception):
    """An approval or regeneration that can't be done now, with the reason."""


def _waiting(job_id: str) -> queue.Entry:
    entry = queue.get(job_id)
    if not entry or entry.status != "approve":
        raise Refused("This resume isn't waiting for your approval.")
    return entry


def _kept(entry: queue.Entry, lines: list[int] | None, skills: list[str] | None) -> None:
    """Only what you ticked stays: the resume is rebuilt when anything was unticked."""
    keep_lines = entry.new_lines if lines is None else [a for i, a in enumerate(entry.new_lines) if i in set(lines)]
    keep_skills = entry.new_skills if skills is None else [s for s in entry.new_skills if s["name"] in set(skills)]
    if len(keep_lines) == len(entry.new_lines) and len(keep_skills) == len(entry.new_skills):
        return
    wording = Wording.model_validate({**entry.wording, "added": [Added(**a) for a in keep_lines],
                                      "skills": [NewSkill(**s) for s in keep_skills]})
    agent.rebuild_resume(entry, wording)


def approve(job_id: str, lines: list[int] | None = None, skills: list[str] | None = None) -> queue.Entry:
    entry = _waiting(job_id)
    _kept(entry, lines, skills)
    track = [entry.job.track] if entry.job.track in ("frontend", "fullstack", "ai") else []
    profile = load_profile()  # what an earlier approval already added is skipped
    have_lines = {b.text.lower() for j in profile.jobs for b in j.bullets}
    have_skills = {s.name.lower() for s in profile.skills}
    changes = [edits.AddBullet(company=a["company"], text=a["text"], tracks=track) for a in entry.new_lines
               if a["text"].lower() not in have_lines] + \
              [edits.AddSkill(name=s["name"], tracks=track) for s in entry.new_skills if s["name"].lower() not in have_skills]
    if changes:
        try:
            save_profile(edits.apply(profile, changes))
        except edits.EditError as reason:
            raise Refused(f"Couldn't add it to your profile: {reason}")
    entry.status = reach.after_prepared(entry)  # waiting on a connection, or Ready (D45)
    entry.resume_copy = folders.resume_copy(entry.resume, entry.job.company, entry.job.role, load_profile().name)
    queue.save(entry)
    return entry


def regenerate(job_id: str, note: str) -> queue.Entry:
    entry = _waiting(job_id)
    if entry.regenerations >= MAX_REGENERATIONS:
        raise Refused(f"Already written {MAX_REGENERATIONS + 1} times: approve this one, or Not now.")
    entry.regenerations, entry.note = entry.regenerations + 1, note.strip()[:500]
    entry.redo_resume, entry.status, entry.tries = True, "queued", 0
    queue.save(entry)
    agent.wake()
    return entry
