"""Missing skills and the new lines that show them (D40, D42): found and checked by code, ticked by you.

    missing_skills(gaps)                      the skills the posting asks for that your profile lacks: code's gaps
                                              (choose.py), at most MAX_MISSING_SKILLS, each offered for your tick
    checked(answer, version, profile, gaps)   Claude's new lines that pass code's checks, with notes on any dropped:
                                              each names one of your jobs as it is on the resume and shows one of the
                                              missing skills; at most 1 per job and MAX_NEW_LINES in all; no longer
                                              than MAX_LINE_CHARS; not a line you already have
    placed(version, added, skills)            the resume with each new line leading its job and new skills first
"""

from pydantic import BaseModel

from ..profile.model import Bullet, Profile
from ..profile.versions import Version
from .rules import MAX_LINE_CHARS, MAX_MISSING_SKILLS, MAX_NEW_LINES


class Added(BaseModel):
    company: str  # the job it goes under, as on your resume
    text: str
    answers: str  # the missing skill it shows


class NewSkill(BaseModel):
    name: str
    answers: str = "The posting asks for it"


def missing_skills(gaps: list[str]) -> list[NewSkill]:
    return [NewSkill(name=g) for g in gaps[:MAX_MISSING_SKILLS]]


def checked(answer: dict, version: Version, profile: Profile, gaps: list[str]) -> tuple[list[Added], list[str]]:
    companies = {j.company.lower(): j.company for j in version.jobs}
    have = {b.text.lower() for j in profile.jobs for b in j.bullets}
    missing = {g.lower(): g for g in gaps}
    added, notes, used = [], [], set()
    for item in answer.get("new_lines") or []:
        company = companies.get(str(item.get("company", "")).strip().lower())
        skill = missing.get(str(item.get("skill", "")).strip().lower())
        text = str(item.get("text", "")).strip()
        if (len(added) >= MAX_NEW_LINES or not company or company in used or not skill or not text
                or len(text) > MAX_LINE_CHARS or text.lower() in have):
            notes.append(f"Left out a proposed new line: “{text[:60]}”")
            continue
        used.add(company)
        added.append(Added(company=company, text=text, answers=skill))
    return added, notes


def placed(version: Version, added: list[Added], skills: list[NewSkill]) -> Version:
    def lead(job):
        new = [Bullet(text=a.text, tracks=[version.track]) for a in added if a.company == job.company]
        return job.model_copy(update={"bullets": new + list(job.bullets)}) if new else job
    return version.model_copy(update={"jobs": [lead(j) for j in version.jobs],
                                      "skills": [s.name for s in skills] + list(version.skills)})
