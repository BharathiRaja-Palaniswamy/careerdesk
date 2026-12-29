"""Your LinkedIn connections, from LinkedIn's own export of your data, matched to companies.

CareerDesk never reads LinkedIn. You download your own data: LinkedIn > Settings > Data privacy >
Get a copy of your data > Connections. LinkedIn emails a link to Connections.csv; you import it under
the Applications board. It is kept only on your computer (in the database, never committed).

The file starts with a few lines of notes, then the columns:
    First Name, Last Name, URL, Email Address, Company, Position, Connected On
A connection's Company is where they work now (as they wrote it on their profile), so it is
matched to a job's company the way H-1B names are: "Stripe, Inc." and "Stripe" are one company.
"""

import csv
import io
import re

from pydantic import BaseModel

from ..jobs.h1b import employer_key
from ..jobs.store import connect

COLUMNS = ("First Name", "Last Name", "URL", "Email Address", "Company", "Position", "Connected On")


class Connection(BaseModel):
    name: str
    url: str
    email: str
    company: str
    position: str
    connected_on: str


class BadFile(ValueError):
    """Not LinkedIn's Connections.csv, with the reason."""


def _table(db) -> None:
    db.execute("""CREATE TABLE IF NOT EXISTS connections (company_key TEXT NOT NULL, data TEXT NOT NULL)""")


def parse(text: str) -> list[Connection]:
    """The connections in a Connections.csv's text (its notes lines skipped)."""
    lines = text.splitlines()
    start = next((i for i, line in enumerate(lines) if line.startswith("First Name,")), None)
    if start is None:
        raise BadFile("This isn't LinkedIn's Connections.csv: no \"First Name, Last Name, ...\" heading.")
    rows = csv.DictReader(io.StringIO("\n".join(lines[start:])))
    missing = [c for c in COLUMNS if c not in (rows.fieldnames or [])]
    if missing:
        raise BadFile(f"This file has no {', '.join(missing)} column.")
    people = []
    for row in rows:
        name = f"{row['First Name']} {row['Last Name']}".strip()
        if name and row["Company"]:
            people.append(Connection(name=name[:120], url=row["URL"][:300], email=row["Email Address"][:200],
                                     company=row["Company"][:200], position=row["Position"][:200],
                                     connected_on=row["Connected On"][:40]))
    return people


def save(people: list[Connection]) -> None:
    """Replace your connections with a newly imported file's."""
    with connect() as db:
        _table(db)
        db.execute("DELETE FROM connections")
        db.executemany("INSERT INTO connections (company_key, data) VALUES (?, ?)",
                       [(employer_key(p.company), p.model_dump_json()) for p in people])


def at(company: str) -> list[Connection]:
    """Your connections who work at `company` now."""
    key = employer_key(company)
    if not key:
        return []
    with connect() as db:
        _table(db)
        return [Connection.model_validate_json(row["data"])
                for row in db.execute("SELECT data FROM connections WHERE company_key = ?", (key,))]


# The groups a connection's position puts them in, most useful for a referral first.
GROUPS = [
    ("Recruiting", re.compile(r"recruit|talent|sourc|hiring|people partner", re.I)),
    ("Engineering managers", re.compile(r"engineering manager|manager,? engineering|head of engineering|"
                                        r"director of engineering|engineering director|vp,? engineering|\bem\b", re.I)),
]
TRACK_WORDS = {"frontend": r"front[ -]?end|\bui\b|web|react", "fullstack": r"full[ -]?stack|product engineer",
               "ai": r"\bai\b|\bml\b|machine learning|llm|applied"}


def _group(position: str, track: str) -> str:
    for name, words in GROUPS:
        if words.search(position):
            return name
    if re.search(TRACK_WORDS.get(track, "$^"), position, re.I):
        return "Engineers in your track"
    if re.search(r"engineer|developer", position, re.I):
        return "Other engineers"
    return "Everyone else"


ORDER = [name for name, _ in GROUPS] + ["Engineers in your track", "Other engineers", "Everyone else"]


def grouped(company: str, track: str) -> list[dict]:
    """Your connections at `company`, grouped by what they do, most useful group first:
    [{"group": "Recruiting", "people": [...]}, ...]. Empty groups are left out."""
    groups: dict[str, list[dict]] = {}
    for person in sorted(at(company), key=lambda p: p.name):
        groups.setdefault(_group(person.position, track), []).append(person.model_dump())
    return [{"group": name, "people": groups[name]} for name in ORDER if name in groups]


def count() -> int:
    with connect() as db:
        _table(db)
        return db.execute("SELECT COUNT(*) FROM connections").fetchone()[0]
