"""The apply routes.

    POST /api/apply                    {"job_id", "company", "role", "track", "url", "description"}: make your
                                       resume tailored to the posting, on one page (resume/), open the application
                                       in a browser window and fill it (browser.py); never submits
    POST /api/apply/{id}/status        {"status"}: "applied" when you submitted it; later interview, offer, closed
    GET  /api/apply/{id}/resume        the exact resume PDF used for this application
    GET  /api/applications             every application, newest first (the Applications board)
    GET  /api/answers, PUT /api/answers   your answer bank (answers.py)
"""

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ..jobs import store as jobs
from ..review import queue as review
from ..resume.base import saved_base
from ..resume.onepage import one_page
from ..profile.model import Track
from ..profile.store import load_profile
from ..profile.versions import version
from . import answers, folders, store
from .browser import can_open, open_and_fill
from ..resume.pdf import make_pdf
from ..resume.rules import file_name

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


@router.post("/apply")
def apply(job: Job) -> Applied:
    profile = load_profile()
    app = store.create(job.job_id, job.company, job.role, job.track, job.url)
    found = jobs.posting(job.job_id)
    posting = f"{found.title}\n{found.description}" if found else job.description
    prepared = review.get(job.job_id)
    if prepared and prepared.status == "ready" and prepared.resume_copy and Path(prepared.resume_copy).is_file():
        resume = Path(prepared.resume_copy)  # the file saved at Ready: the resume as you approved it (D41)
        app.folder, app.changes = resume.parent.name, prepared.changes
    else:
        app.folder = folders.new_folder(job.company, job.role)
        resume = folders.root() / app.folder / file_name(profile.name)
        if posting:  # tailored to this posting from your saved resume for the title (D32), reworded only (D41)
            base, started = saved_base(profile, job.role, job.track)
            app.changes = [started] + one_page(profile, job.track, posting, resume, base=base).changes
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
    if not app or not app.resume or not (folders.root() / app.folder / app.resume).exists():
        raise HTTPException(status_code=404, detail="No resume for this application.")
    return FileResponse(folders.root() / app.folder / app.resume, media_type="application/pdf", filename=app.resume)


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
