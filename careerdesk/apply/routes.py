"""The apply routes.

    POST /api/apply                    {"job_id", "company", "role", "track", "url", "description"}: make your
                                       resume tailored to the posting, on one page (resume/), open the application
                                       in a browser window and fill it (browser.py); never submits
    POST /api/apply/{id}/status        {"status"}: "applied" when you submitted it; later interview, offer, closed
    GET  /api/apply/{id}/resume        the exact resume PDF used for this application
    GET  /api/applications             every application, newest first (the Applications board)
    GET  /api/answers, PUT /api/answers   your answer bank (answers.py)
"""

import shutil
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ..jobs import store as jobs
from ..jobs.store import db_path
from ..review import queue as review
from ..resume.onepage import one_page
from ..profile.model import Track
from ..profile.store import load_profile
from ..profile.versions import version
from . import answers, store
from .browser import can_open, open_and_fill
from ..resume.pdf import make_pdf
from ..resume.rules import file_name, folder_name

router = APIRouter(prefix="/api")


class Job(BaseModel):
    job_id: str = Field(max_length=200)
    company: str = Field(min_length=1, max_length=120)
    role: str = Field(min_length=1, max_length=200)
    track: Track
    url: str = Field(default="", max_length=1000)
    description: str = Field(default="", max_length=20000)  # a job you brought: its text (found jobs are looked up)


class Status(BaseModel):
    status: str


class Applied(BaseModel):
    application: store.Application
    opened: bool  # False: not a Greenhouse, Lever or Ashby form; apply by hand with the resume and answers
    error: str = ""


def _root() -> Path:
    return db_path().parent / "applications"


def _new_folder(company: str, role: str) -> str:
    """ "Stripe - Senior Frontend Engineer", or "… (2)" when you applied to the same role before. """
    base = folder_name(company, role)
    name, n = base, 1
    while (_root() / name).exists():
        n += 1
        name = f"{base} ({n})"
    return name


@router.post("/apply")
def apply(job: Job) -> Applied:
    profile = load_profile()
    app = store.create(job.job_id, job.company, job.role, job.track, job.url)
    app.folder = _new_folder(job.company, job.role)
    resume = _root() / app.folder / file_name(profile.name)
    found = jobs.posting(job.job_id)
    posting = f"{found.title}\n{found.description}" if found else job.description
    prepared = review.get(job.job_id)
    if prepared and prepared.status == "ready" and Path(prepared.resume).exists():  # the review agent made it
        resume.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(prepared.resume, resume)
        app.changes = prepared.changes
    elif posting:  # tailored to this posting, on one page
        app.changes = one_page(profile, job.track, posting, resume).changes
    else:  # nothing to tailor to: the track's version
        make_pdf(version(profile, job.track), resume)
    app.resume = resume.name
    opened = can_open(job.url)
    result = open_and_fill(app, answers.load(), resume) if opened else {}
    app.filled, app.left = result.get("filled", []), result.get("left", [])
    if not opened:
        app.note = "Not a Greenhouse, Lever or Ashby form: apply on the company's page with this resume and your answers."
    store.save(app)
    return Applied(application=store.get(app.id) or app, opened=opened, error=result.get("error", ""))


@router.post("/apply/{app_id}/status")
def set_status(app_id: str, body: Status) -> store.Application:
    if body.status not in store.STATUSES:
        raise HTTPException(status_code=422, detail=f"Status must be one of {', '.join(store.STATUSES)}.")
    app = store.set_status(app_id, body.status)
    if not app:
        raise HTTPException(status_code=404, detail="No such application.")
    return app


@router.get("/apply/{app_id}/resume")
def resume_file(app_id: str) -> FileResponse:
    app = store.get(app_id)
    if not app or not app.resume or not (_root() / app.folder / app.resume).exists():
        raise HTTPException(status_code=404, detail="No resume for this application.")
    return FileResponse(_root() / app.folder / app.resume, media_type="application/pdf", filename=app.resume)


@router.get("/applications")
def applications() -> list[store.Application]:
    return store.all_applications()


@router.get("/answers")
def get_answers() -> answers.Answers:
    return answers.load()


@router.put("/answers")
def put_answers(body: answers.Answers) -> answers.Answers:
    answers.save(body)
    return body
