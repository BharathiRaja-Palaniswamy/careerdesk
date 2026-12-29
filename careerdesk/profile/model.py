"""Your profile as data: the facts from your resume, and what you are looking for.

Everything CareerDesk writes about you (a summary, a resume version, later a
cover letter) is built from these facts. Nothing else is a source, so nothing
it shows can claim more than your resume does.

A track is one kind of role you are applying for. Each bullet and skill says
which tracks it speaks to, so a resume version for a track can put those first.
"""

from datetime import date
from typing import Literal

from pydantic import BaseModel, Field

Track = Literal["frontend", "fullstack", "ai"]
TRACKS: tuple[Track, ...] = ("frontend", "fullstack", "ai")
TRACK_NAMES: dict[Track, str] = {"frontend": "Frontend", "fullstack": "Full-stack", "ai": "AI product"}


class Bullet(BaseModel):
    """One line of experience, as written in your resume."""

    text: str
    tracks: list[Track] = Field(default_factory=list)  # the tracks this line is evidence for


class Job(BaseModel):
    """One role you held."""

    title: str
    company: str
    location: str
    start: str  # "YYYY-MM"
    end: str | None = None  # "YYYY-MM"; None while you are still there
    about: str = ""  # the one line under the title
    bullets: list[Bullet]

    def months(self, today: date) -> int:
        """How long you held it, in whole months."""
        start_year, start_month = map(int, self.start.split("-"))
        end_year, end_month = map(int, self.end.split("-")) if self.end else (today.year, today.month)
        return (end_year - start_year) * 12 + (end_month - start_month)


class Project(BaseModel):
    """Something you built outside a job, that you approved as evidence."""

    name: str
    about: str
    link: str = ""
    bullets: list[Bullet]


class Skill(BaseModel):
    name: str
    tracks: list[Track] = Field(default_factory=list)


class Education(BaseModel):
    degree: str
    school: str
    location: str
    finished: str  # "YYYY-MM"


class Preferences(BaseModel):
    """What you are looking for: the rules matching applies (module 2)."""

    tracks: list[Track]
    levels: list[str]  # "senior", "staff"
    remote: str  # where remote roles may be: "US"
    onsite_areas: list[str]  # where hybrid and on-site roles may be: "Bay Area"
    needs_sponsorship: bool
    weekly_target: int


class Profile(BaseModel):
    name: str
    headline: str  # one line for every track, as on LinkedIn
    location: str
    email: str
    phone: str
    summaries: dict[Track, str]  # the opening paragraph of each track's resume
    skills: list[Skill]
    jobs: list[Job]  # newest first
    projects: list[Project] = Field(default_factory=list)
    education: list[Education]
    preferences: Preferences
