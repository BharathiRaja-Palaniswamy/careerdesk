"""Where found jobs are kept: SQLite, in storage/careerdesk.db (never committed).

    postings   one row per posting that is your kind of role, with the day it was first seen,
               and its source: "board" (a company's own job board), "adzuna" or "remotive"
    companies  companies discovered beyond data/companies.json (discover.py), and names that
               were tried and had no readable board (system "")
    calls      requests to sources with a daily limit (Remotive: 4 a day), by day
    dismissed  jobs you said "Not interested" to: they stay hidden, across reloads and refreshes
    h1b        per employer: H-1B filings for computer occupations and their median yearly wage
               (h1b.py, from the Department of Labor file you import), and which file it came from
    refresh    one row: when the boards were last read, and what happened

A refresh replaces each company's board postings with what its board shows now, and
all of Adzuna's postings with its latest results, so a closed posting disappears. A
posting seen before keeps its first-seen day, so a repost of an old job doesn't look
new. CAREERDESK_DB names another file (tests).
"""

import json
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .model import Posting

ROOT = Path(__file__).resolve().parents[2]


def db_path() -> Path:
    return Path(os.getenv("CAREERDESK_DB") or ROOT / "storage" / "careerdesk.db")


@contextmanager
def connect():
    path = db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("""CREATE TABLE IF NOT EXISTS postings (key TEXT PRIMARY KEY, company TEXT NOT NULL,
                  track TEXT NOT NULL, first_seen TEXT NOT NULL, data TEXT NOT NULL, source TEXT NOT NULL DEFAULT 'board')""")
    if "source" not in [row["name"] for row in db.execute("PRAGMA table_info(postings)")]:
        db.execute("ALTER TABLE postings ADD COLUMN source TEXT NOT NULL DEFAULT 'board'")  # a database from before Adzuna
    db.execute("""CREATE TABLE IF NOT EXISTS companies (name TEXT NOT NULL, system TEXT NOT NULL, board TEXT NOT NULL,
                  found_by TEXT NOT NULL, found_on TEXT NOT NULL)""")
    db.execute("CREATE TABLE IF NOT EXISTS h1b (employer TEXT PRIMARY KEY, filings INTEGER NOT NULL, wage INTEGER, file TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS dismissed (job_id TEXT PRIMARY KEY, day TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS calls (source TEXT NOT NULL, day TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS refresh (id INTEGER PRIMARY KEY CHECK (id = 1), data TEXT NOT NULL)")
    try:
        yield db
        db.commit()
    finally:
        db.close()


def _replace(db, where: str, args: tuple, found: list[tuple[Posting, str]], source: str, today: str) -> None:
    seen = {row["key"]: row["first_seen"] for row in db.execute(f"SELECT key, first_seen FROM postings WHERE {where}", args)}
    db.execute(f"DELETE FROM postings WHERE {where}", args)
    db.executemany("INSERT OR REPLACE INTO postings (key, company, track, first_seen, data, source) VALUES (?, ?, ?, ?, ?, ?)",
                   [(p.key, p.company, track, seen.get(p.key, today), p.model_dump_json(), source) for p, track in found])


def replace_company(company: str, found: list[tuple[Posting, str]], today: str) -> None:
    """`company`'s board postings become `found` ((posting, track) pairs); first-seen days are kept."""
    with connect() as db:
        _replace(db, "company = ? AND source = 'board'", (company,), found, "board", today)


def replace_source(source: str, found: list[tuple[Posting, str]], today: str) -> None:
    """A search source's postings ("adzuna", "remotive") become `found`: its latest results, nothing older."""
    with connect() as db:
        _replace(db, "source = ?", (source,), found, source, today)


def calls_on(source: str, day: str) -> int:
    with connect() as db:
        return db.execute("SELECT COUNT(*) FROM calls WHERE source = ? AND day = ?", (source, day)).fetchone()[0]


def add_call(source: str, day: str) -> None:
    with connect() as db:
        db.execute("INSERT INTO calls (source, day) VALUES (?, ?)", (source, day))


def postings() -> list[tuple[Posting, str, str]]:
    """Every kept posting: (posting, track, first-seen day)."""
    with connect() as db:
        return [(Posting.model_validate_json(row["data"]), row["track"], row["first_seen"])
                for row in db.execute("SELECT data, track, first_seen FROM postings")]


def posting(key: str) -> Posting | None:
    """One kept posting by its key, or None."""
    with connect() as db:
        row = db.execute("SELECT data FROM postings WHERE key = ?", (key,)).fetchone()
    return Posting.model_validate_json(row["data"]) if row else None


def dismiss(job_id: str, day: str) -> None:
    with connect() as db:
        db.execute("INSERT OR IGNORE INTO dismissed (job_id, day) VALUES (?, ?)", (job_id, day))


def dismissed() -> set[str]:
    with connect() as db:
        return {row["job_id"] for row in db.execute("SELECT job_id FROM dismissed")}


def add_company(name: str, system: str, board: str, found_by: str, today: str) -> None:
    with connect() as db:
        db.execute("INSERT INTO companies (name, system, board, found_by, found_on) VALUES (?, ?, ?, ?, ?)",
                   (name, system, board, found_by, today))


def discovered() -> list[dict]:
    """Companies discovered with a readable board that still exists: {name, system, board, found_by}, newest first."""
    with connect() as db:
        return [dict(row) for row in db.execute(
            "SELECT name, system, board, found_by FROM companies WHERE system != '' "
            "AND found_by NOT LIKE '%(board gone)' ORDER BY found_on DESC")]


def retire_company(system: str, board: str) -> None:
    """A discovered board that no longer exists: marked gone, so it is neither read nor discovered again."""
    with connect() as db:
        db.execute("UPDATE companies SET found_by = found_by || ' (board gone)' WHERE system = ? AND board = ? "
                   "AND found_by NOT LIKE '%(board gone)'", (system, board))


def known_companies() -> dict[str, set]:
    """Every board and company name already known (discovered, or tried without a board)."""
    with connect() as db:
        rows = list(db.execute("SELECT name, system, board FROM companies"))
    return {"boards": {(r["system"], r["board"].lower()) for r in rows if r["system"]},
            "names": {r["name"].lower() for r in rows}}


def save_h1b(summary: dict[str, tuple[int, int | None]], file: str) -> None:
    """Replace the H-1B history with a newly imported file's."""
    with connect() as db:
        db.execute("DELETE FROM h1b")
        db.executemany("INSERT INTO h1b (employer, filings, wage, file) VALUES (?, ?, ?, ?)",
                       [(key, n, wage, file) for key, (n, wage) in summary.items()])


def h1b() -> tuple[dict[str, tuple[int, int | None]], str]:
    """({employer key: (filings, median wage)}, the file it came from); empty and "" before any import."""
    with connect() as db:
        rows = list(db.execute("SELECT employer, filings, wage, file FROM h1b"))
    return {r["employer"]: (r["filings"], r["wage"]) for r in rows}, rows[0]["file"] if rows else ""


def save_refresh(report: dict) -> None:
    with connect() as db:
        db.execute("INSERT OR REPLACE INTO refresh (id, data) VALUES (1, ?)", (json.dumps(report),))


def last_refresh() -> dict | None:
    with connect() as db:
        row = db.execute("SELECT data FROM refresh WHERE id = 1").fetchone()
    return json.loads(row["data"]) if row else None
