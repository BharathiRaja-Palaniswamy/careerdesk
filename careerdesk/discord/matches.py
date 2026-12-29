"""The roles the agent's tools found in each thread, by id (m1, m2, ...): what `queue` may queue.

Claude never describes a job to queue: it names an id that code gave it, and the job is built from
the posting code read from the company's board. A queued match remembers its review queue job, so the
thread hears once when that job is Ready (ready.py).

    discord_matches  thread, id, the posting, its track and fit, the rule it breaks ("" when none),
                     the review queue job id once queued, and the last status told in the thread
"""

from pydantic import BaseModel

from ..jobs.model import Posting
from ..jobs.store import connect


class Match(BaseModel):
    thread: str
    id: str
    posting: Posting
    track: str
    score: int
    rule: str = ""  # why your rules would hide it; "" when it passes them
    job_id: str = ""  # its review queue job, once queued
    told: str = ""  # the status already posted in the thread


def _table(db) -> None:
    db.execute("""CREATE TABLE IF NOT EXISTS discord_matches (thread TEXT NOT NULL, id TEXT NOT NULL, data TEXT NOT NULL,
                  PRIMARY KEY (thread, id))""")


def save(match: Match) -> None:
    with connect() as db:
        _table(db)
        db.execute("INSERT OR REPLACE INTO discord_matches (thread, id, data) VALUES (?, ?, ?)",
                   (match.thread, match.id, match.model_dump_json()))


def in_thread(thread: str) -> list[Match]:
    with connect() as db:
        _table(db)
        rows = db.execute("SELECT data FROM discord_matches WHERE thread = ?", (thread,)).fetchall()
    return sorted((Match.model_validate_json(r["data"]) for r in rows), key=lambda m: int(m.id[1:]))


def add(thread: str, posting: Posting, track: str, score: int, rule: str) -> Match:
    """A new match in `thread`; the same posting found again keeps its id."""
    found = in_thread(thread)
    for match in found:
        if match.posting.key == posting.key and posting.key != "pasted":
            return match
    match = Match(thread=thread, id=f"m{len(found) + 1}", posting=posting, track=track, score=score, rule=rule)
    save(match)
    return match


def queued() -> list[Match]:
    """Every match that was queued, in any thread."""
    with connect() as db:
        _table(db)
        rows = db.execute("SELECT data FROM discord_matches").fetchall()
    return [m for m in (Match.model_validate_json(r["data"]) for r in rows) if m.job_id]
