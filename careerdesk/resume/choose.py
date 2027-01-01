"""Your resume, tailored to one posting, by code: chosen and ordered, never rewritten.

Starting from the resume version for the posting's track (profile/versions.py):

    lines     each line is scored by how much it speaks to the posting:
                  3 for each skill of yours the posting asks for that the line mentions
                  1 for each other word it shares with the posting's themes: words the posting
                    uses at least twice, not counting skills (already scored) or generic words
                    like "frontend" or "engineering" (at most 4)
                  2 when the line is tagged for the posting's track
                  3 when it shows a measurable result (a number or a %): what recruiters look for
              In each job the best lines lead and the weakest are left out, so the resume
              fits on one page (KEEP: how many each job keeps, newest job first)
    skills    the skills the posting asks for come first
    projects  kept when one of their lines speaks to the posting or the track

Every line is your own, word for word; a test checks it. "What changed" lists every line
that moved up or was left out, so you can see exactly what the tailoring did.
"""

import re
from collections import Counter

from pydantic import BaseModel

from ..jobs.score import ALIASES, OTHER_TECH, _asks
from ..jobs.skills import KNOWN_SKILLS
from ..profile.model import Bullet, Profile
from ..profile.versions import Version, version
from .additions import Added, NewSkill
from .rules import KEEP, KEEP_PROJECT, MAX_SKILLS, RESULT, SHARED_CAP, STOP



class Tailored(BaseModel):
    version: Version
    asked: list[str]  # your skills the posting asks for
    changes: list[str]  # what moved up, what was left out
    gaps: list[str]  # what the posting asks for that your profile doesn't have
    reworded: list[dict[str, str]] = []  # {"before", "after"}: lines Claude reworded (writer.py)
    worded_by: str = "code"  # "claude" once Claude's checked wording is on the page
    fits: bool = False  # Claude found your resume already fits: nothing to approve (D40)
    fit_reason: str = ""  # why it fits, or what it needed
    added: list[Added] = []  # new lines on the page, waiting for your approval
    new_skills: list[NewSkill] = []  # missing skills on the page, waiting for your tick
    wording: dict = {}  # the writer's checked wording (writer.Wording), for a rebuild after your ticks


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z][a-z0-9+#.-]{3,}", text.lower()) if w not in STOP}


def _short(text: str, length: int = 70) -> str:
    return text if len(text) <= length else text[:length].rsplit(" ", 1)[0] + "…"


def tailor(profile: Profile, track: str, posting: str, keep: tuple[int, ...] = KEEP, base: Version | None = None) -> Tailored:
    """The resume version for `track`, tailored to the posting's text. `base`: your saved profile resume (D32): its
    lines are yours, in your order (not ranked), and `keep` only trims from the end of each role."""
    picked = base is not None
    base = base or version(profile, track)
    asked = [s.name for s in profile.skills if _asks(posting, ALIASES.get(s.name, [s.name]))]
    counts = Counter(w for w in re.findall(r"[a-z][a-z0-9+#.-]{3,}", posting.lower()) if w not in STOP)
    skill_words = {w for name in asked for word in ALIASES.get(name, [name]) for w in _words(word)}
    posting_words = {w for w, n in counts.items() if n >= 2} - skill_words  # its themes, skills apart

    def score(bullet: Bullet) -> float:
        skills = sum(1 for name in asked if _asks(bullet.text, ALIASES.get(name, [name])))
        shared = min(SHARED_CAP, len(_words(bullet.text) & posting_words))
        return 3 * skills + shared + (2 if track in bullet.tracks else 0) + (3 if RESULT.search(bullet.text) else 0)

    changes, jobs = [], []
    for index, job in enumerate(base.jobs):
        ranked = list(job.bullets) if picked else sorted(job.bullets, key=score, reverse=True)  # stable sort
        limit = keep[min(index, len(keep) - 1)]
        kept, dropped = ranked[:limit], ranked[limit:]
        if kept and job.bullets and kept[0].text != job.bullets[0].text:
            changes.append(f"{job.company}: moved up “{_short(kept[0].text)}”")
        if dropped:
            changes.append(f"{job.company}: left out {len(dropped)} less related line{'s' if len(dropped) > 1 else ''}")
        jobs.append(job.model_copy(update={"bullets": kept}))

    projects = []
    for project in base.projects:
        ranked = list(project.bullets) if picked else sorted(project.bullets, key=score, reverse=True)[:KEEP_PROJECT]
        if picked or any(score(b) > 1 for b in ranked):
            projects.append(project.model_copy(update={"bullets": ranked}))
        else:
            changes.append(f"Left out the {project.name} project: it doesn't speak to this posting")

    skills = asked + [s for s in base.skills if s not in asked]
    if skills[:MAX_SKILLS] != base.skills[:MAX_SKILLS] and asked:
        changes.insert(0, f"Skills now start with what the posting asks for: {', '.join(asked[:6])}")
    if len(skills) > MAX_SKILLS:
        changes.append(f"Left out {len(skills) - MAX_SKILLS} skills it doesn't ask for: {', '.join(skills[MAX_SKILLS:])}")

    have = {s.name.lower() for s in profile.skills}
    gaps = [t for t in dict.fromkeys(KNOWN_SKILLS + OTHER_TECH)  # the skills it asks for that you lack (D42)
            if t.lower() not in have and _asks(posting, [t], capitals=True)]
    tailored = base.model_copy(update={"jobs": jobs, "projects": projects, "skills": skills[:MAX_SKILLS]})
    return Tailored(version=tailored, asked=asked, changes=changes, gaps=gaps)


def shorter(keep: tuple[int, ...]) -> tuple[int, ...] | None:
    """One line fewer for the jobs that keep the most, or None when it can't get shorter."""
    if max(keep) <= 2:
        return None
    top = max(keep)
    return tuple(k - 1 if k == top else k for k in keep)
