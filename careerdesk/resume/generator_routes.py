"""The resume generator's routes, and your profile resumes.

    POST   /api/builder/draft   {"title", "track"?}  every line of your profile for that title; ticked: what you kept
                                                     in that title's saved resume, else code's choice (a preset title
                                                     knows its track; a custom one says it)
    POST   /api/builder/save    {Choice}             build the resume from what you ticked and keep it as that
                                                     title's profile resume (replacing the one before)
    GET    /api/resumes                              your profile resumes, newest first, each marked stale when your
                                                     profile changed since it was built
    GET    /api/resumes/{slug}/pdf?download=true     one of them as a PDF: shown in the browser, or downloaded
    DELETE /api/resumes/{slug}                       remove one
"""

import tempfile
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ..profile.model import Track
from ..profile.store import load_profile
from . import saved
from .generator import BuildError, Choice, Draft, build, draft
from .onepage import pages
from .pdf import make_pdf
from .rules import TITLES, file_name

router = APIRouter(prefix="/api")


class Wanted(BaseModel):
    title: str = Field(min_length=1, max_length=80)
    track: Track | None = None


@router.post("/builder/draft")
def make_draft(body: Wanted) -> Draft:
    kept = saved.get(body.title)
    track = body.track or (kept.track if kept else None) or TITLES.get(body.title)
    if not track:
        raise HTTPException(status_code=400, detail="Pick which kind of role this title is: Frontend, Full-stack or AI.")
    return draft(load_profile(), body.title, track, kept.choice if kept and kept.track == track else None)


@router.post("/builder/save")
def save_resume(choice: Choice) -> saved.Saved:
    profile = load_profile()
    try:
        made = build(profile, choice)
    except BuildError as reason:
        raise HTTPException(status_code=400, detail=str(reason))
    with tempfile.TemporaryDirectory(prefix="careerdesk-") as folder:
        pdf = make_pdf(made, Path(folder) / "resume.pdf")
        return saved.save(choice, profile, pdf, pages(pdf))


@router.get("/resumes")
def resumes() -> list[saved.Saved]:
    return saved.every(load_profile())


@router.get("/resumes/{name}/pdf")
def resume_pdf(name: str, download: bool = False) -> FileResponse:
    path = saved.pdf_path(name)
    if not path.exists():
        raise HTTPException(status_code=404, detail="No resume by that name.")
    return FileResponse(path, media_type="application/pdf", filename=file_name(load_profile().name),
                        content_disposition_type="attachment" if download else "inline")


@router.delete("/resumes/{name}")
def remove_resume(name: str) -> dict:
    saved.remove(name)
    return {"removed": saved.slug(name)}
