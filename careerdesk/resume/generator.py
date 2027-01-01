"""The resume generator, step 1: pick points from your profile for a title, and build the resume.

    draft(title)   every line of your profile, grouped by job and project; the ones you kept in that title's
                   saved resume (saved.py) come first and are ticked, or else the ones code would choose for
                   the title (the same one-page choice tailoring makes: choose.py and
                   onepage.py, in your own wording), the rest follow, unticked, in your order
    build(choice)  the resume from what you ticked, in your order, with the title's summary when it has one.
                   Every line must be one of your profile's lines, word for word; anything else is refused
                   (BuildError). Polishing lines and adding your own points change your profile first (D43,
                   polish.py), so the lines stay your profile's.

A title is a resume, not a track: Product Engineer uses the Full-stack track's matching and summary.
"""

import tempfile
from pathlib import Path

from pydantic import BaseModel, Field

from ..profile.model import TRACK_NAMES, Profile, Track
from ..profile.versions import Version, version
from .onepage import one_page
from .rules import TITLES
from .writer import Wording

class BuildError(ValueError):
    """A choice that isn't from your profile, with what was wrong."""


class Line(BaseModel):
    text: str
    picked: bool


class Part(BaseModel):
    kind: str  # "job" or "project"
    index: int  # its place in your profile
    heading: str  # "Senior Software Engineer · Northwind"
    dates: str = ""
    lines: list[Line]


class Draft(BaseModel):
    title: str
    track: Track
    track_name: str
    summary: str
    skills: list[str]  # every skill of yours: the chosen ones first
    chosen_skills: list[str]  # the ones ticked
    parts: list[Part]


class Chosen(BaseModel):
    kind: str
    index: int
    lines: list[str] = Field(max_length=20)  # the ticked lines, in your order; empty leaves the part out


class Choice(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    track: Track
    summary: str = Field(default="", max_length=400)  # the title's summary (D43); "" uses your track's summary
    skills: list[str] = Field(max_length=40)
    parts: list[Chosen] = Field(max_length=30)


def _lines(picked: list[str], every: list[str]) -> list[Line]:
    return [Line(text=t, picked=True) for t in picked] + [Line(text=t, picked=False) for t in every if t not in picked]


def _your_words(*_, **__) -> Wording:
    return Wording()  # the starting picks keep your wording; rephrasing is a choice you make per line


def _codes_choice(profile: Profile, title: str, track: Track) -> Choice:
    """What code would tick for the title: the one-page choice tailoring makes, in your own wording."""
    with tempfile.TemporaryDirectory(prefix="careerdesk-") as folder:  # printed only to check it fits one page
        made = one_page(profile, track, title, Path(folder) / "draft.pdf", word=_your_words).version
    by_job = {(j.company, j.start): [b.text for b in j.bullets] for j in made.jobs}
    by_project = {p.name: [b.text for b in p.bullets] for p in made.projects}
    parts = [Chosen(kind="job", index=i, lines=by_job.get((j.company, j.start), [])) for i, j in enumerate(profile.jobs)]
    parts += [Chosen(kind="project", index=i, lines=by_project.get(p.name, [])) for i, p in enumerate(profile.projects)]
    return Choice(title=title, track=track, skills=made.skills[:40], parts=parts)


def draft(profile: Profile, title: str, track: Track, kept: Choice | None = None) -> Draft:
    """Every line of your profile for `title`. Ticked: what you kept last time (`kept`, a saved resume), else code's
    choice. Lines added to your profile since are listed too, unticked, so a rebuild shows what's new."""
    picks = kept or _codes_choice(profile, title, track)
    ticked = {(c.kind, c.index): c.lines for c in picks.parts}
    parts = [Part(kind="job", index=i, heading=f"{job.title} · {job.company}", dates=f"{job.start} – {job.end or 'now'}",
                  lines=_lines([t for t in ticked.get(("job", i), []) if t in {b.text for b in job.bullets}],
                               [b.text for b in job.bullets]))
             for i, job in enumerate(profile.jobs)]
    parts += [Part(kind="project", index=i, heading=p.name,
                   lines=_lines([t for t in ticked.get(("project", i), []) if t in {b.text for b in p.bullets}],
                                [b.text for b in p.bullets]))
              for i, p in enumerate(profile.projects)]
    yours = [s.name for s in profile.skills]
    skills = [s for s in picks.skills if s in yours] + [s for s in yours if s not in picks.skills]
    return Draft(title=title, track=track, track_name=TRACK_NAMES[track],
                 summary=(kept.summary if kept and kept.summary else profile.summaries[track]), skills=skills, chosen_skills=[s for s in picks.skills if s in yours], parts=parts)


def build(profile: Profile, choice: Choice) -> Version:
    base = version(profile, choice.track)
    known = {s.name for s in profile.skills}
    if set(choice.skills) - known:
        raise BuildError(f"Not a skill on your profile: {', '.join(sorted(set(choice.skills) - known))}")
    jobs, projects = [], []
    for chosen in choice.parts:
        group = profile.jobs if chosen.kind == "job" else profile.projects if chosen.kind == "project" else None
        if group is None or not 0 <= chosen.index < len(group):
            raise BuildError("A part that isn't in your profile.")
        part = group[chosen.index]
        yours = {b.text: b for b in part.bullets}
        missing = [t for t in chosen.lines if t not in yours]
        if missing:
            raise BuildError(f"Not a line of yours, word for word: “{missing[0][:60]}”")
        if chosen.lines:
            picked = part.model_copy(update={"bullets": [yours[t] for t in chosen.lines]})
            (jobs if chosen.kind == "job" else projects).append((chosen.index, picked))
    if not jobs:
        raise BuildError("Tick at least one line from a job.")
    return base.model_copy(update={"title": choice.title, "skills": choice.skills,  # jobs stay newest first
                                   "summary": choice.summary.strip() or base.summary,
                                   "jobs": [j for _, j in sorted(jobs, key=lambda x: x[0])],
                                   "projects": [p for _, p in sorted(projects, key=lambda x: x[0])]})
