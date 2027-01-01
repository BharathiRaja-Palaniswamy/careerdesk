"""Where each application's files live (D34): storage/applications/<Company> - <Role>/<Your_Name>_Resume.pdf.

    root()                     storage/applications
    new_folder(company, role)  "Stripe - Senior Frontend Engineer", or "… (2)" when that folder already exists
    resume_copy(source, company, role, person)  the prepared resume copied into a new folder, named for recruiters;
                                                returns its path (the file you attach, and the one Apply sends)
"""

import shutil
from pathlib import Path

from ..jobs.store import db_path
from ..resume.rules import file_name, folder_name


def root() -> Path:
    return db_path().parent / "applications"


def new_folder(company: str, role: str) -> str:
    base = folder_name(company, role)
    name, n = base, 1
    while (root() / name).exists():
        n += 1
        name = f"{base} ({n})"
    return name


def resume_copy(source: str, company: str, role: str, person: str) -> str:
    target = root() / new_folder(company, role) / file_name(person)
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(source, target)
    return str(target)
