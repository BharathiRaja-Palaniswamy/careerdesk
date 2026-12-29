"""The tailoring routes (Add a posting).

    POST /api/tailor      {"text"}: a job link or a post's text -> the job, its fit, and your resume
                          tailored to it (what changed, what it asks for, the gaps)
    POST /api/tailor/pdf  {"text", "track"}: the tailored resume as a one-page PDF to download, worded
                          for the posting by Claude when it is on (the preview above shows code's choice
                          of lines in your own wording)
"""

import shutil
import tempfile
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask
from pydantic import BaseModel, Field

from ..jobs.brought import resolve
from ..jobs.fetch import FetchError
from ..profile.model import Track
from ..profile.store import load_profile
from ..referral.link import Unreadable
from ..referral.read import MAX_TEXT, Read, read
from .onepage import one_page
from .choose import Tailored, tailor
from .rules import file_name

router = APIRouter(prefix="/api/tailor")
READ_ERRORS = (FetchError, KeyError, IndexError, ValueError, TypeError)


class Brought(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_TEXT)
    track: Track | None = None  # for the PDF: the track the preview used


class Preview(BaseModel):
    job: Read
    description: str  # the post's text, kept so Apply can tailor to it again
    tailored: Tailored


def _posting(text: str):
    try:
        return resolve(text)
    except Unreadable as reason:
        raise HTTPException(status_code=400, detail=str(reason))
    except READ_ERRORS:
        raise HTTPException(status_code=400, detail="I couldn't read that job link. Paste the post's text instead.")


@router.post("")
def preview(body: Brought) -> Preview:
    posting, link = _posting(body.text)
    profile = load_profile()
    job = read("", link, profile, posting)
    text = f"{posting.title}\n{posting.description}"
    return Preview(job=job, description=text, tailored=tailor(profile, job.track, text))


@router.post("/pdf")
def pdf(body: Brought) -> FileResponse:
    posting, link = _posting(body.text)
    profile = load_profile()
    track = body.track or read("", link, profile, posting).track
    folder = Path(tempfile.mkdtemp(prefix="careerdesk-"))
    path = folder / file_name(profile.name)
    one_page(profile, track, f"{posting.title}\n{posting.description}", path)
    return FileResponse(path, media_type="application/pdf", filename=path.name,
                        background=BackgroundTask(shutil.rmtree, folder, ignore_errors=True))  # gone once sent
