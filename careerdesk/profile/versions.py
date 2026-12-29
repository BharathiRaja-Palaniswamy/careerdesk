"""A resume version for one track, and a short summary of the whole profile.

A version never writes anything new. It only chooses and orders lines that
are already in your profile:

    summary   the track's own summary paragraph
    skills    the track's skills first, then the rest, each in your order
    jobs      every job, newest first; in each, the bullets that speak to the
              track first, then the others, each group in your order
    projects  only the projects with at least one bullet for the track

Because every line comes from the profile as it is written, a version can't
claim more than your resume does. (Tailoring to one job posting, module 3,
keeps the same rule.)
"""

from datetime import date

from pydantic import BaseModel

from .model import TRACK_NAMES, TRACKS, Bullet, Education, Job, Profile, Project, Track


class Version(BaseModel):
    """One resume, ready to show or turn into a file."""

    track: Track
    track_name: str
    name: str
    headline: str
    title: str = ""  # the role it is for, printed under your name ("AI Engineer"); "" prints none
    contact: list[str]
    summary: str
    skills: list[str]
    jobs: list[Job]
    projects: list[Project]
    education: list[Education]


def _first(bullets: list[Bullet], track: Track) -> list[Bullet]:
    """The bullets for `track` first, then the rest; the order within each group is kept."""
    return [b for b in bullets if track in b.tracks] + [b for b in bullets if track not in b.tracks]


def version(profile: Profile, track: Track) -> Version:
    """Your resume, ordered for `track`."""
    skills = [s.name for s in profile.skills if track in s.tracks] + \
             [s.name for s in profile.skills if track not in s.tracks]
    jobs = [job.model_copy(update={"bullets": _first(job.bullets, track)}) for job in profile.jobs]
    projects = [p.model_copy(update={"bullets": _first(p.bullets, track)})
                for p in profile.projects if any(track in b.tracks for b in p.bullets)]
    return Version(track=track, track_name=TRACK_NAMES[track], name=profile.name, headline=profile.headline,
                   contact=[profile.location, profile.phone, profile.email], summary=profile.summaries[track],
                   skills=skills, jobs=jobs, projects=projects, education=profile.education)


class TrackStrength(BaseModel):
    track: Track
    track_name: str
    evidence: int  # how many lines in your resume speak to this track
    top: list[str]  # the first few of them, from your newest jobs


class Summary(BaseModel):
    """The profile at a glance, worked out by code from the facts."""

    name: str
    headline: str
    location: str
    years: int  # time in roles, added up (gaps between jobs not counted)
    current: str  # "Senior Software Engineer at Northwind"
    tracks: list[TrackStrength]


def summary(profile: Profile, today: date | None = None) -> Summary:
    """Your profile at a glance: experience, and how much evidence backs each track."""
    today = today or date.today()
    months = sum(job.months(today) for job in profile.jobs)
    now = profile.jobs[0]
    lines = [b for job in profile.jobs for b in job.bullets] + [b for p in profile.projects for b in p.bullets]
    strengths = [TrackStrength(track=t, track_name=TRACK_NAMES[t],
                               evidence=sum(t in b.tracks for b in lines),
                               top=[b.text for b in lines if t in b.tracks][:3])
                 for t in TRACKS if t in profile.preferences.tracks]
    return Summary(name=profile.name, headline=profile.headline, location=profile.location, years=months // 12,
                   current=f"{now.title} at {now.company}", tracks=strengths)
