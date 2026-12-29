"""Versions of your profile: every change you apply saves a new one.

    history/001.json   {"number", "note", "saved", "profile"}   the profile as it was read from your resume
    history/002.json   ...                                      after your first change, and so on

The history sits next to the profile file (data/private/history/ for yours), so
it is private the same way. Restoring an old version saves it again as the
newest, so no version is ever lost.
"""

import json
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel

from .model import Profile
from .store import load_profile, profile_path, save_profile


class Saved(BaseModel):
    number: int
    note: str
    saved: str  # "2026-11-22 10:40"


def _folder() -> Path:
    return profile_path().parent / "history"


def _files() -> list[Path]:
    return sorted(_folder().glob("*.json"))


def _write(profile: Profile, note: str, number: int) -> Saved:
    meta = Saved(number=number, note=note, saved=datetime.now().strftime("%Y-%m-%d %H:%M"))
    _folder().mkdir(parents=True, exist_ok=True)
    record = {**meta.model_dump(), "profile": profile.model_dump()}
    (_folder() / f"{number:03d}.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    return meta


def versions() -> list[Saved]:
    """Every saved version, newest first. The first call saves the current profile as version 1."""
    if not _files():
        _write(load_profile(), "From your resume", 1)
    return [Saved(**{k: v for k, v in json.loads(f.read_text(encoding="utf-8")).items() if k != "profile"})
            for f in reversed(_files())]


def save(profile: Profile, note: str) -> Saved:
    """`profile` becomes the current profile and a new version."""
    number = versions()[0].number + 1
    save_profile(profile)
    return _write(profile, note, number)


def read(number: int) -> Profile:
    path = _folder() / f"{number:03d}.json"
    if not path.exists():
        raise FileNotFoundError(f"There is no version {number}.")
    return Profile.model_validate(json.loads(path.read_text(encoding="utf-8"))["profile"])


def restore(number: int) -> Saved:
    """Version `number` becomes current again, saved as a new version."""
    return save(read(number), f"Restored version {number}")
