"""The review queue: the jobs in the Applications window (Up next, review/window.py) or asked for directly, and how
far the review agent has got.

Kept in SQLite (the same database as the jobs), so the queue survives a restart and the
Applications board keeps its cards.

    upnext     in the Applications window's Up next, waiting for your Proceed (the agent never touches it)
    queued     waiting for the agent
    preparing  the agent is working on it (Entry.step says which step)
    approve    prepared, with a customized resume waiting for your approval (approval.py, D40)
    waiting    resume ready; you reach out to a connection there first (reach.py, D45); 24 hours after you send
    ready      everything is prepared: press Apply when you want
    closed     the posting isn't open any more
    attention  the agent couldn't finish after MAX_TRIES (Entry.problem says why)

A job is queued once: adding it again changes nothing.
"""

from datetime import datetime

from pydantic import BaseModel, field_validator

from ..jobs.model import https_only
from ..jobs.store import connect

MAX_TRIES = 3


class Job(BaseModel):
    """What the agent needs about the job: from your Jobs list (Up next, Next in line) or a job you brought."""

    job_id: str
    company: str
    role: str
    track: str
    url: str = ""
    location: str = ""
    score: int = 0
    description: str = ""  # a job you brought: its text (found jobs are looked up)
    source: str = ""  # where you asked for it: "" (this app) or "discord" (your Discord channel)

    @field_validator("url")
    @classmethod
    def _https(cls, url: str) -> str:
        return https_only(url)


class Entry(BaseModel):
    job: Job
    status: str = "queued"
    step: str = ""
    problem: str = ""
    tries: int = 0
    added: str
    updated: str
    still_open: bool | None = None  # None: couldn't tell (not a Greenhouse, Lever or Ashby job)
    resume: str = ""  # the tailored PDF, a path under storage/review/
    base_note: str = ""  # which resume it started from: your saved one for the title, or your whole profile (D32)
    reached_to: str = ""  # who you messaged while it waited on a connection (D45)
    reached_out: str = ""  # when: "2027-01-01T15:05"; 24 hours later it's Ready to apply
    resume_copy: str = ""  # at Ready: <Company> - <Role>/<Your_Name>_Resume.pdf, the file you attach (apply/folders.py)
    changes: list[str] = []
    reworded: list[dict[str, str]] = []  # {"before", "after"}: the summary and lines Claude rewrote (one voice)
    worded_by: str = "code"  # "claude" or "code"
    fits: bool = False  # Claude found your profile resume already fits (no approval needed)
    fit_reason: str = ""  # why it fits, or what it needed
    new_lines: list[dict] = []  # new lines on the resume, waiting for your approval: {"company", "text", "answers"}
    new_skills: list[dict] = []  # new skills, waiting for your approval: {"name", "answers"}
    wording: dict = {}  # the writer's checked wording, to rebuild the resume with only what you tick (D42)
    regenerations: int = 0  # how many times you asked for the resume again
    note: str = ""  # what you asked for on the last Regenerate
    redo_resume: bool = False  # Regenerate: the agent runs only the resume step again
    asked: list[str] = []
    gaps: list[str] = []
    questions: list[str] = []  # the form's questions your answer bank can't answer
    interview: list[str] = []  # the interview process, in the posting's own words (empty when it says nothing)
    connections: list[dict] = []  # your connections there, grouped by role (worked out each time the queue is read)
    known: int = 0  # how many of your connections work there in all


def _now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _table(db) -> None:
    db.execute("CREATE TABLE IF NOT EXISTS review (job_id TEXT PRIMARY KEY, data TEXT NOT NULL)")


def add(job: Job, status: str = "queued") -> Entry:
    """Queue `job` ("queued": for the agent now; "upnext": waiting for your Proceed), unless it is already queued."""
    existing = get(job.job_id)
    if existing:
        return existing
    entry = Entry(job=job, status=status, added=_now(), updated=_now())
    save(entry)
    return entry


def save(entry: Entry) -> None:
    entry.updated = _now()
    with connect() as db:
        _table(db)
        db.execute("INSERT OR REPLACE INTO review (job_id, data) VALUES (?, ?)", (entry.job.job_id, entry.model_dump_json()))


def get(job_id: str) -> Entry | None:
    with connect() as db:
        _table(db)
        row = db.execute("SELECT data FROM review WHERE job_id = ?", (job_id,)).fetchone()
    return Entry.model_validate_json(row["data"]) if row else None


def entries() -> list[Entry]:
    """Every job in the queue, in the order you added them."""
    with connect() as db:
        _table(db)
        found = [Entry.model_validate_json(row["data"]) for row in db.execute("SELECT data FROM review")]
    return sorted(found, key=lambda e: e.added)


def next_queued() -> Entry | None:
    return next((e for e in entries() if e.status == "queued"), None)


def remove(job_id: str) -> None:
    with connect() as db:
        _table(db)
        db.execute("DELETE FROM review WHERE job_id = ?", (job_id,))


def resume_stuck() -> None:
    """After a restart, a job left "preparing" goes back in the queue."""
    for entry in entries():
        if entry.status == "preparing":
            entry.status, entry.step = "queued", ""
            save(entry)
