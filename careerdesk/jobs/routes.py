"""The jobs routes.

    GET  /api/jobs           every kept job as a card (listing.py), and when the boards were last read
    POST /api/jobs/refresh   read every source now (refresh.py); 409 while one runs or just ran
    GET  /api/jobs/sources   every source CareerDesk may read, with its limits and cost (catalog.py)
    POST /api/jobs/not-interested  {"job_id"}: hide a job for good (it stays in the Hidden tab)
"""

from datetime import date

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..profile.store import load_profile
from . import guard, store
from .catalog import SOURCES, Source
from .listing import Job, jobs
from .refresh import refresh

router = APIRouter(prefix="/api/jobs")


class JobList(BaseModel):
    jobs: list[Job]
    refresh: dict | None  # {"at", "companies", "read", "kept", "failed", ...}; None before the first refresh
    h1b_file: str  # the imported Department of Labor file; "" before any import


@router.get("")
def job_list() -> JobList:
    found_by = {c["name"].lower(): c["found_by"] for c in store.discovered()}
    h1b, h1b_file = store.h1b()
    return JobList(jobs=jobs(store.postings(), load_profile(), date.today(), found_by, h1b, store.dismissed()),
                   refresh=store.last_refresh(), h1b_file=h1b_file)


@router.post("/refresh")
def refresh_now() -> dict:
    try:
        return refresh()
    except guard.Busy as reason:
        raise HTTPException(status_code=409, detail=str(reason))


class Hide(BaseModel):
    job_id: str


@router.post("/not-interested")
def not_interested(body: Hide) -> dict:
    store.dismiss(body.job_id, date.today().isoformat())
    return {"hidden": body.job_id}


@router.get("/sources")
def sources() -> list[Source]:
    return SOURCES
