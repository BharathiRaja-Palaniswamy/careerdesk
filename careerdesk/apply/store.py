"""Your applications, kept in the same SQLite file as the jobs (storage/careerdesk.db, never committed).

    applications  one row per job you applied to (or are applying to): the job, its status,
                  what was filled, what was left for you, and the exact resume file used

    status   filling    the form is open in a browser window, waiting for you to press Submit
             applied    you submitted it (you said so, or the page said "thank you")
             interview, offer, closed   moved by you on the Applications board
"""

import json
import uuid
from datetime import datetime

from pydantic import BaseModel

from ..jobs.store import connect

STATUSES = ("filling", "applied", "interview", "offer", "closed")


class Application(BaseModel):
    id: str
    job_id: str
    company: str
    role: str
    track: str
    url: str
    status: str
    started: str  # "2026-11-22 15:10"
    applied: str = ""  # when you submitted it
    folder: str = ""  # its folder in storage/applications/: "<Company> - <Role>" (rules.folder_name)
    resume: str = ""  # the PDF used, a file name in that folder (rules.file_name)
    filled: list[str] = []  # the questions CareerDesk answered
    left: list[str] = []  # the questions left for you
    changes: list[str] = []  # how the resume was tailored to this posting
    note: str = ""


def _table(db) -> None:
    db.execute("CREATE TABLE IF NOT EXISTS applications (id TEXT PRIMARY KEY, data TEXT NOT NULL)")


def create(job_id: str, company: str, role: str, track: str, url: str) -> Application:
    app = Application(id=uuid.uuid4().hex[:12], job_id=job_id, company=company, role=role, track=track, url=url,
                      status="filling", started=datetime.now().strftime("%Y-%m-%d %H:%M"))
    save(app)
    return app


def save(app: Application) -> None:
    with connect() as db:
        _table(db)
        db.execute("INSERT OR REPLACE INTO applications (id, data) VALUES (?, ?)", (app.id, app.model_dump_json()))


def get(app_id: str) -> Application | None:
    with connect() as db:
        _table(db)
        row = db.execute("SELECT data FROM applications WHERE id = ?", (app_id,)).fetchone()
    return Application.model_validate_json(row["data"]) if row else None


def all_applications() -> list[Application]:
    """Every application, newest first."""
    with connect() as db:
        _table(db)
        apps = [Application.model_validate_json(row["data"]) for row in db.execute("SELECT data FROM applications")]
    return sorted(apps, key=lambda a: a.started, reverse=True)


def set_status(app_id: str, status: str) -> Application | None:
    app = get(app_id)
    if app:
        app.status = status
        if status == "applied" and not app.applied:
            app.applied = datetime.now().strftime("%Y-%m-%d %H:%M")
        save(app)
    return app


def as_json(apps: list[Application]) -> str:
    return json.dumps([a.model_dump() for a in apps])
