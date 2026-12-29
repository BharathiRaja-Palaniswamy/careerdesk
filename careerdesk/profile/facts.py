"""Your profile as the Profile page shows it: what you know, what you achieved, what you did at each job.

Everything here is worked out by code from the profile's own facts; nothing is written for you.

    skills        grouped: "Core" (a skill for every track you want), then by the first track it serves
    achievements  every line with a measurable result (a number or a %: RESULT), with where it happened
    jobs          newest first, each with its dates, how long, its one-line about and all its lines
"""

from datetime import date

from pydantic import BaseModel

from ..resume.rules import RESULT
from .model import TRACK_NAMES, Bullet, Education, Profile, Project


class Achievement(BaseModel):
    text: str
    where: str  # the company or project


class JobCard(BaseModel):
    title: str
    company: str
    location: str
    dates: str  # "2024-03 – now"
    length: str  # "1 yr 9 mos"
    about: str
    lines: list[Bullet]


class Facts(BaseModel):
    name: str
    headline: str
    location: str
    email: str
    phone: str
    years: int
    skills: dict[str, list[str]]  # group name -> skill names, in your order
    achievements: list[Achievement]
    jobs: list[JobCard]
    projects: list[Project]
    education: list[Education]


def _length(months: int) -> str:
    years, rest = divmod(months, 12)
    parts = [f"{years} yr{'s' if years != 1 else ''}"] if years else []
    parts += [f"{rest} mo{'s' if rest != 1 else ''}"] if rest else []
    return " ".join(parts) or "less than a month"


def _skills(profile: Profile) -> dict[str, list[str]]:
    wanted = set(profile.preferences.tracks)
    groups: dict[str, list[str]] = {"Core": []}
    for skill in profile.skills:
        if wanted and wanted <= set(skill.tracks):
            groups["Core"].append(skill.name)
        else:
            name = TRACK_NAMES[skill.tracks[0]] if skill.tracks else "Other"
            groups.setdefault(name, []).append(skill.name)
    return {name: names for name, names in groups.items() if names}


def facts(profile: Profile, today: date | None = None) -> Facts:
    today = today or date.today()
    jobs = [JobCard(title=j.title, company=j.company, location=j.location, dates=f"{j.start} – {j.end or 'now'}",
                    length=_length(j.months(today)), about=j.about, lines=j.bullets) for j in profile.jobs]
    achievements = [Achievement(text=b.text, where=j.company) for j in profile.jobs for b in j.bullets if RESULT.search(b.text)]
    achievements += [Achievement(text=b.text, where=p.name) for p in profile.projects for b in p.bullets if RESULT.search(b.text)]
    return Facts(name=profile.name, headline=profile.headline, location=profile.location, email=profile.email,
                 phone=profile.phone, years=sum(j.months(today) for j in profile.jobs) // 12, skills=_skills(profile),
                 achievements=achievements, jobs=jobs, projects=profile.projects, education=profile.education)
