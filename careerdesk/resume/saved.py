"""Profile resumes: the resumes you built with the generator, one per title, kept to preview and download.

    data/private/resumes/<slug>.json   what you picked (generator.Choice), when, and a fingerprint of your profile
    data/private/resumes/<slug>.pdf    the resume as built
Both are your data: never committed. Building a title again replaces its resume.

A resume is a snapshot of your profile. When the profile changes (a confirmed addition, an edit), the
fingerprint no longer matches and the resume says "new facts: rebuild"; nothing changes on its own.
"""

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel

from ..profile.model import Profile
from ..profile.store import load_profile, profile_path
from .generator import Choice


class Saved(BaseModel):
    slug: str  # "ai-engineer": the title, for file names and addresses
    title: str
    track: str
    made: str  # "2026-12-21 14:05"
    pages: int
    stale: bool = False  # your profile changed since it was built
    choice: Choice


def folder() -> Path:
    return profile_path().parent / "resumes"


def slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:60] or "resume"


def fingerprint(profile: Profile) -> str:
    return hashlib.sha256(profile.model_dump_json().encode()).hexdigest()[:16]


def pdf_path(name: str) -> Path:
    return folder() / f"{slug(name)}.pdf"


def save(choice: Choice, profile: Profile, pdf: Path, pages: int) -> Saved:
    """Keep the resume just built (`pdf`) for its title, replacing the one before."""
    name = slug(choice.title)
    folder().mkdir(parents=True, exist_ok=True)
    pdf_path(name).write_bytes(pdf.read_bytes())
    saved = Saved(slug=name, title=choice.title, track=choice.track, made=datetime.now().strftime("%Y-%m-%d %H:%M"),
                  pages=pages, choice=choice)
    record = {**saved.model_dump(exclude={"stale"}), "fingerprint": fingerprint(profile)}
    (folder() / f"{name}.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    return saved


def every(profile: Profile) -> list[Saved]:
    """Every saved resume, newest first, each marked stale when your profile changed since."""
    now = fingerprint(profile)
    found = []
    for path in folder().glob("*.json") if folder().exists() else []:
        record = json.loads(path.read_text(encoding="utf-8"))
        found.append(Saved(**{k: v for k, v in record.items() if k != "fingerprint"}, stale=record.get("fingerprint") != now))
    return sorted(found, key=lambda s: s.made, reverse=True)


def get(name: str, profile: Profile | None = None) -> Saved | None:
    """The saved resume for a title; marked stale when `profile` (yours, when not given) changed since it was built."""
    path = folder() / f"{slug(name)}.json"
    if not path.exists():
        return None
    record = json.loads(path.read_text(encoding="utf-8"))
    now = fingerprint(profile or load_profile())
    return Saved(**{k: v for k, v in record.items() if k != "fingerprint"}, stale=record.get("fingerprint") != now)


def remove(name: str) -> None:
    for path in (folder() / f"{slug(name)}.json", pdf_path(name)):
        path.unlink(missing_ok=True)
