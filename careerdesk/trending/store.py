"""The trending companies from the last finding, kept in the jobs database so labels survive a restart.

    replace(companies, today)  the new finding replaces the old one
    all()                      {company name in lower case: Company}
"""

from pydantic import BaseModel

from ..jobs.store import connect


class Company(BaseModel):
    name: str
    group: str  # "AI & breakout startups", "Scaleups & enterprise tech" or "Remote-first companies"
    focus: str  # what it builds
    why: str  # why now, from the search results
    source_url: str  # the result that says so
    found_on: str


def _table(db) -> None:
    db.execute("""CREATE TABLE IF NOT EXISTS trending (name TEXT PRIMARY KEY, data TEXT NOT NULL)""")


def replace(companies: list[Company]) -> None:
    with connect() as db:
        _table(db)
        db.execute("DELETE FROM trending")
        db.executemany("INSERT OR REPLACE INTO trending (name, data) VALUES (?, ?)",
                       [(c.name.lower(), c.model_dump_json()) for c in companies])


def all() -> dict[str, Company]:
    with connect() as db:
        _table(db)
        return {row["name"]: Company.model_validate_json(row["data"]) for row in db.execute("SELECT name, data FROM trending")}
