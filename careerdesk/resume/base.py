"""Which resume a job's tailoring starts from (D32): your saved profile resume for the job's title, when you have one.

    title_for(role, track)          "Product Engineer" when the role's title says Product, else the track's title
                                    (Frontend Engineer, Full Stack Engineer, AI Engineer)
    saved_base(profile, role, track)  (the saved resume as a Version, or None; a note for "What changed"): a saved
                                    resume older than your profile is still used and the note says to rebuild it;
                                    none saved (or one that no longer matches your profile's lines): None
"""

import re

from ..profile.model import Profile
from ..profile.versions import Version
from . import saved
from .generator import BuildError, build

TRACK_TITLES = {"frontend": "Frontend Engineer", "fullstack": "Full Stack Engineer", "ai": "AI Engineer"}


def title_for(role: str, track: str) -> str:
    return "Product Engineer" if re.search(r"\bproduct\b", role, re.I) else TRACK_TITLES.get(track, "Full Stack Engineer")


def saved_base(profile: Profile, role: str, track: str) -> tuple[Version | None, str]:
    title = title_for(role, track)
    kept = saved.get(title, profile)
    if not kept:
        return None, f"No saved {title} resume: made from your whole profile (build one on Profile to choose its lines)"
    try:
        base = build(profile, kept.choice)
    except BuildError as reason:
        return None, f"Your saved {title} resume no longer matches your profile ({reason}): made from your whole profile"
    note = f"Started from your saved {title} resume"
    if kept.stale:
        note += ": it's older than your profile, so rebuild it on Profile to include your new facts"
    return base, note
