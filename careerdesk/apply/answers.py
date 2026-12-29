"""Your answer bank: what application forms ask, answered once by you, reused on every form.

Kept in data/private/answers.json (never committed). The first time, it is filled from your
profile (name, email, phone, city, sponsorship) and saved; you can change any answer on the
Applications screen. Nothing is ever guessed: a question with no answer here is left for you on
the form, and listed so you see it.
"""

import json
from pathlib import Path

from pydantic import BaseModel

from ..profile.store import load_profile, profile_path


class Answers(BaseModel):
    first_name: str = ""
    last_name: str = ""
    email: str = ""
    phone: str = ""
    city: str = ""  # "San Francisco, CA"
    country: str = "United States"
    current_company: str = ""  # from your profile: your current (or latest) employer
    how_heard: str = ""  # "How did you hear about this job?": your choice, e.g. "Company website"
    linkedin: str = ""  # your profile's address
    github: str = ""
    website: str = ""
    authorized_to_work: str = "Yes"  # "Are you legally authorized to work in the US?"
    needs_sponsorship: str = ""  # "Will you now or in the future require sponsorship?" "Yes" or "No"
    # Voluntary self-identification: only what you choose to give; a blank one is always left for you.
    gender: str = ""
    transgender: str = ""
    orientation: str = ""
    disability: str = ""
    veteran: str = ""
    ethnicity: str = ""


def _path() -> Path:
    return profile_path().parent / "answers.json"


def load() -> Answers:
    """Your answers; the first time, filled from your profile and saved."""
    path = _path()
    profile = load_profile()
    if path.exists():
        saved = json.loads(path.read_text(encoding="utf-8"))
        if "current_company" not in saved and profile.jobs:  # saved before this answer existed: fill it once
            saved["current_company"] = profile.jobs[0].company
            save(Answers.model_validate(saved))
        return Answers.model_validate(saved)
    *first, last = profile.name.split() or [""]  # the last word is the family name: "Mary Ann | Lee"
    answers = Answers(first_name=" ".join(first), last_name=last, email=profile.email, phone=profile.phone,
                      city=profile.location, current_company=profile.jobs[0].company if profile.jobs else "",
                      needs_sponsorship="Yes" if profile.preferences.needs_sponsorship else "No")
    save(answers)
    return answers


def save(answers: Answers) -> None:
    _path().write_text(json.dumps(answers.model_dump(), indent=2), encoding="utf-8")
