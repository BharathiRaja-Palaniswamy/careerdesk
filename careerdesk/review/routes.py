"""The review routes.

    POST   /api/review                {job}: "I'm interested": queue the job for the review agent
    GET    /api/review                every job in the review queue, with its status, what's ready, and your
                                      connections there grouped by role (worked out now, from your import)
    DELETE /api/review/{job_id}       skip: take the job out of the queue
    POST   /api/review/{job_id}/retry try again after "attention"
    GET    /api/review/{job_id}/resume  the tailored one-page resume the agent made
    POST   /api/connections           {"csv"}: import LinkedIn's Connections.csv (its text)
    GET    /api/connections           how many connections are imported
"""

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ..profile.store import load_profile
from ..resume.rules import file_name
from . import agent, connections, queue

router = APIRouter(prefix="/api")


class Csv(BaseModel):
    csv: str = Field(min_length=1, max_length=20_000_000)


@router.post("/review")
def add(job: queue.Job) -> queue.Entry:
    entry = queue.add(job)
    agent.wake()
    return entry


@router.get("/review")
def review() -> list[queue.Entry]:
    found = queue.entries()
    for entry in found:
        entry.connections = connections.grouped(entry.job.company, entry.job.track)
        entry.known = sum(len(group["people"]) for group in entry.connections)
    return found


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
