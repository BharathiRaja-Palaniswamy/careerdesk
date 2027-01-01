"""The resume generator's step 2 routes (D43): a summary for the title, polishing lines, and your own points.

    POST /api/builder/summary  {"title", "lines"}   Claude's summary for the title, checked (503: Claude off; 422: failed)
    POST /api/builder/polish   {"lines"}            {"changes": [{"before", "after"}], "notes"}: one voice, checked
    POST /api/builder/accept   {"changes"}          the accepted rewordings replace those lines in your profile
    POST /api/builder/point    {"kind", "index", "text", "track"}  your own point, added under that job or project
Accepting and adding change your profile (profile/edits.py), so saved resumes say "rebuild".
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..claude import client
from ..profile import edits
from ..profile.model import Track
from ..profile.store import load_profile, save_profile
from . import polish

router = APIRouter(prefix="/api/builder")


class ForTitle(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    lines: list[str] = Field(default_factory=list, max_length=60)


class Lines(BaseModel):
    lines: list[str] = Field(min_length=1, max_length=60)


class Change(BaseModel):
    before: str = Field(min_length=1, max_length=400)
    after: str = Field(min_length=1, max_length=400)


class Accepted(BaseModel):
    changes: list[Change] = Field(min_length=1, max_length=60)


class Point(BaseModel):
    kind: str = Field(pattern="^(job|project)$")
    index: int = Field(ge=0)
    text: str = Field(min_length=3, max_length=300)
    track: Track


def _apply(changes: list) -> None:
    try:
        save_profile(edits.apply(load_profile(), changes))
    except edits.EditError as reason:
        raise HTTPException(status_code=409, detail=str(reason))


@router.post("/summary")
def summary(body: ForTitle) -> dict:
    try:
        return {"summary": polish.title_summary(load_profile(), body.title.strip(), body.lines)}
    except client.Unavailable as reason:
        raise HTTPException(status_code=503, detail=str(reason))
    except polish.Refused as reason:
        raise HTTPException(status_code=422, detail=str(reason))


@router.post("/polish")
def polish_lines(body: Lines) -> dict:
    profile = load_profile()
    current = {b.text for j in profile.jobs if j.end is None for b in j.bullets}
    try:
        changes, notes = polish.polished(profile, body.lines, current)
    except client.Unavailable as reason:
        raise HTTPException(status_code=503, detail=str(reason))
    return {"changes": changes, "notes": notes}


@router.post("/accept")
def accept(body: Accepted) -> dict:
    _apply([edits.RewordBullet(find=c.before, text=c.after.strip()) for c in body.changes])
    return {"accepted": len(body.changes)}


@router.post("/point")
def add_point(body: Point) -> dict:
    profile = load_profile()
    group = profile.jobs if body.kind == "job" else profile.projects
    if body.index >= len(group):
        raise HTTPException(status_code=404, detail="That job or project isn't in your profile.")
    place = group[body.index]
    name = getattr(place, "company", None) or place.name
    text = body.text.strip()
    _apply([edits.AddBullet(company=name, text=text, tracks=[body.track])])
    return {"text": text}
