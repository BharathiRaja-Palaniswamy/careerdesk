"""H-1B history per company, from the Department of Labor's LCA disclosure file.

Every H-1B job starts with a Labor Condition Application (LCA); the Department of
Labor publishes them all, with the employer, the job's occupation and the wage. That
makes it the best public signal of whether a company sponsors engineers, and what
it pays them.

dol.gov refuses automated downloads, so CareerDesk never fetches it. You download the
quarterly file in your browser (dol.gov/agencies/eta/foreign-labor/performance, "LCA
Programs", the .xlsx) and import it once:

    .venv/bin/python -m careerdesk.jobs.h1b ~/Downloads/LCA_Disclosure_Data_FY2026_Q4.xlsx

The import keeps, for each employer, only computer occupations (SOC codes 15-xxxx) on
certified H-1B applications: how many were filed, and their median yearly wage. Rows
are read one at a time, so a large file is fine; it takes a minute or two.
"""

import re
import statistics
import sys
from pathlib import Path

from . import store

NEEDED = ("CASE_STATUS", "VISA_CLASS", "EMPLOYER_NAME", "SOC_CODE", "WAGE_RATE_OF_PAY_FROM", "WAGE_UNIT_OF_PAY")
PER_YEAR = {"year": 1, "month": 12, "bi-weekly": 26, "week": 52, "hour": 2080}
# Words that differ between a company's everyday name and its legal one: "OpenAI OpCo, LLC" is OpenAI.
LEGAL_WORDS = {"inc", "llc", "ltd", "corp", "corporation", "co", "company", "pbc", "opco", "holdings", "holding",
               "usa", "us", "global", "technologies", "technology", "labs", "platforms", "group", "the"}


class BadFile(ValueError):
    """A file that isn't the LCA disclosure file, with the reason."""


def employer_key(name: str) -> str:
    """ "Stripe, Inc." -> "stripe"; "OpenAI OpCo, LLC" -> "openai"; "Scale AI" -> "scaleai"."""
    words = [w for w in re.findall(r"[a-z0-9]+", name.lower()) if w not in LEGAL_WORDS]
    return "".join(words)


def yearly(amount, unit: str) -> float | None:
    try:
        value = float(str(amount).replace(",", "").replace("$", ""))
    except ValueError:
        return None
    per = PER_YEAR.get((unit or "").strip().lower())
    return value * per if per and value > 0 else None


def summarize(rows, header: list[str]) -> dict[str, tuple[int, int | None]]:
    """{employer key: (filings, median yearly wage)} for certified H-1B computer-occupation rows."""
    missing = [c for c in NEEDED if c not in header]
    if missing:
        raise BadFile(f"This doesn't look like the LCA disclosure file: no {', '.join(missing)} column.")
    at = {name: header.index(name) for name in NEEDED}
    wages: dict[str, list[float]] = {}
    counts: dict[str, int] = {}
    for row in rows:
        def cell(name):
            return row[at[name]] if at[name] < len(row) else None
        if not str(cell("CASE_STATUS") or "").lower().startswith("certified"):
            continue
        if str(cell("VISA_CLASS") or "").strip().upper() != "H-1B" or not str(cell("SOC_CODE") or "").startswith("15-"):
            continue
        key = employer_key(str(cell("EMPLOYER_NAME") or ""))
        if not key:
            continue
        counts[key] = counts.get(key, 0) + 1
        wage = yearly(cell("WAGE_RATE_OF_PAY_FROM"), str(cell("WAGE_UNIT_OF_PAY") or ""))
        if wage:
            wages.setdefault(key, []).append(wage)
    return {key: (n, round(statistics.median(wages[key])) if key in wages else None) for key, n in counts.items()}


def import_file(path: Path) -> int:
    """Read the .xlsx and keep its summary; returns how many employers it has."""
    from openpyxl import load_workbook  # only needed here

    book = load_workbook(path, read_only=True, data_only=True)
    rows = book.worksheets[0].iter_rows(values_only=True)
    header = [str(h or "").strip().upper() for h in next(rows)]
    summary = summarize(rows, header)
    store.save_h1b(summary, path.name)
    return len(summary)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python -m careerdesk.jobs.h1b <LCA_Disclosure_Data_….xlsx>")
    try:
        print(f"Imported H-1B history for {import_file(Path(sys.argv[1]).expanduser()):,} employers.")
    except (BadFile, FileNotFoundError) as reason:
        sys.exit(str(reason))
