"""Where your profile is kept.

    data/private/profile.json   yours: read from your resume, never committed (.gitignore)
    data/sample_profile.json    a made-up person, so the app and its tests run without yours

CAREERDESK_PROFILE can name another file. The profile is read on each request,
so an edit to the file shows on the next page load.
"""

import json
import os
from pathlib import Path

from .model import Profile

ROOT = Path(__file__).resolve().parents[2]
PRIVATE = ROOT / "data" / "private" / "profile.json"
SAMPLE = ROOT / "data" / "sample_profile.json"


def profile_path() -> Path:
    """The profile file in use: the one CAREERDESK_PROFILE names, else yours, else the sample."""
    named = os.getenv("CAREERDESK_PROFILE")
    if named:
        return Path(named)
    return PRIVATE if PRIVATE.exists() else SAMPLE


def load_profile() -> Profile:
    """The profile, checked against its model: a missing or wrong field is an error, not a guess."""
    return Profile.model_validate(json.loads(profile_path().read_text(encoding="utf-8")))


def save_profile(profile: Profile) -> None:
    """Write `profile` as the current one. Only history.save calls this, so every change is a version."""
    profile_path().write_text(json.dumps(profile.model_dump(), indent=2), encoding="utf-8")
