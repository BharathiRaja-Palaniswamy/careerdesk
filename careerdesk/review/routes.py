"""The review routes.

    POST   /api/review                {job}: a job you asked for directly (Add a posting, a referral): straight to
                                      Getting ready (the review agent starts)
    POST   /api/review/next           {job}: "Next in line" on Jobs: into Up next now (review/window.py)
    GET    /api/review                every job in the review queue, with its status, what's ready, and your
                                      connections there grouped by role; tops the window up first (window.fill)
    POST   /api/review/{job_id}/proceed  Up next -> Getting ready
    POST   /api/review/{job_id}/ignore   out of the window and Not interested (Ignore, Not now)
    POST   /api/review/{job_id}/approve  {"lines", "skills"}: what you ticked stays on the resume and joins your
                                         profile (D40, D42); unticked comes off (the resume is rebuilt, no Claude)
    POST   /api/review/{job_id}/regenerate  {"note"}: Claude writes the resume again, following your note
    POST   /api/review/{job_id}/sent     {"name"}: you messaged a connection; Ready to apply 24 hours later (D45)
    POST   /api/review/{job_id}/apply-now  skip the wait on a connection: Ready to apply now
    DELETE /api/review/{job_id}       take the job out of the queue (after you applied, or a closed one)
    POST   /api/review/{job_id}/retry try again after "attention"
    GET    /api/review/{job_id}/resume  the tailored one-page resume the agent made
    POST   /api/connections           {"csv"}: import LinkedIn's Connections.csv (its text)
    GET    /api/connections           how many connections are imported
"""

from datetime import date, datetime
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ..profile.store import load_profile
from ..resume.rules import file_name
from . import agent, approval, connections, queue, reach, window

router = APIRouter(prefix="/api")


class Csv(BaseModel):
    csv: str = Field(min_length=1, max_length=20_000_000)


@router.post("/review")
def add(job: queue.Job) -> queue.Entry:
    entry = queue.add(job)
    agent.wake()
    return entry


@router.post("/review/next")
def next_in_line(job: queue.Job) -> queue.Entry:
    return window.next_in_line(job)


@router.get("/review")
def review() -> list[queue.Entry]:
    reach.release_due(datetime.now())  # 24 hours after you reached out: Ready to apply
    window.fill(date.today())
    found = queue.entries()
    for entry in found:
        entry.connections = connections.grouped(entry.job.company, entry.job.track)
        entry.known = sum(len(group["people"]) for group in entry.connections)
    return found


@router.post("/review/{job_id}/proceed")
def proceed(job_id: str) -> queue.Entry:
    entry = window.proceed(job_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Not in the review queue.")
    return entry


@router.post("/review/{job_id}/ignore")
def ignore(job_id: str) -> dict:
    window.ignore(job_id, date.today())
    return {"ignored": job_id}


class Note(BaseModel):
    note: str = Field(default="", max_length=500)


class Ticked(BaseModel):
    lines: list[int] | None = None  # the new lines you ticked, by position; None: all
    skills: list[str] | None = None  # the missing skills you ticked; None: all


@router.post("/review/{job_id}/approve")
def approve(job_id: str, body: Ticked | None = None) -> queue.Entry:
    try:
        return approval.approve(job_id, body.lines if body else None, body.skills if body else None)
    except approval.Refused as reason:
        raise HTTPException(status_code=409, detail=str(reason))


@router.post("/review/{job_id}/regenerate")
def regenerate(job_id: str, body: Note) -> queue.Entry:
    try:
        return approval.regenerate(job_id, body.note)
    except approval.Refused as reason:
        raise HTTPException(status_code=409, detail=str(reason))


class Sent(BaseModel):
    name: str = Field(min_length=1, max_length=80)


@router.post("/review/{job_id}/sent")
def sent(job_id: str, body: Sent) -> queue.Entry:
    try:
        return reach.sent(job_id, body.name, datetime.now())
    except reach.Refused as reason:
        raise HTTPException(status_code=409, detail=str(reason))


@router.post("/review/{job_id}/apply-now")
def apply_now(job_id: str) -> queue.Entry:
    try:
        return reach.apply_now(job_id)
    except reach.Refused as reason:
        raise HTTPException(status_code=409, detail=str(reason))


@router.delete("/review/{job_id}")
def skip(job_id: str) -> dict:
    queue.remove(job_id)
    return {"removed": job_id}


@router.post("/review/{job_id}/retry")
def retry(job_id: str) -> queue.Entry:
    entry = queue.get(job_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Not in the review queue.")
    entry.status, entry.tries, entry.problem = "queued", 0, ""
    queue.save(entry)
    agent.wake()
    return entry


@router.get("/review/{job_id}/resume")
def resume(job_id: str) -> FileResponse:
    entry = queue.get(job_id)
    if not entry or not entry.resume or not Path(entry.resume).exists():
        raise HTTPException(status_code=404, detail="No resume yet.")
    return FileResponse(entry.resume, media_type="application/pdf", filename=file_name(load_profile().name))


@router.post("/connections")
def import_connections(body: Csv) -> dict:
    try:
        people = connections.parse(body.csv)
    except connections.BadFile as reason:
        raise HTTPException(status_code=400, detail=str(reason))
    connections.save(people)
    return {"imported": len(people)}


@router.get("/connections")
def connection_count() -> dict:
    return {"imported": connections.count()}
