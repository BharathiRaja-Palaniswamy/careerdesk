"""The referral chat's routes.

    POST /api/referral/read   {"text", "url"}  the pasted post, or a pasted job link (link.py): role,
                                               company, fit. A Greenhouse, Lever or Ashby link is read through
                                               its public API; a LinkedIn link is never opened (400, with why)
    POST /api/referral/draft  {"track", "role", "company", "name", "relation", "where", "job_id"?}  the two drafts
                                               (Claude's, checked, or the template); job_id adds the posting
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..profile.model import Track
from ..profile.store import load_profile
from ..jobs import store as jobs_store
from ..jobs.fetch import FetchError
from .draft import Draft, Relation, draft
from ..jobs.brought import resolve
from .link import Unreadable
from .read import MAX_TEXT, Read, read

router = APIRouter(prefix="/api/referral")


class Pasted(BaseModel):
    text: str = Field(min_length=1, max_length=MAX_TEXT)
    url: str = Field(default="", max_length=500)


class Ask(BaseModel):
    track: Track
    role: str = Field(min_length=1, max_length=120)
    company: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=80)
    relation: Relation
    where: str = Field(default="", max_length=80)
    job_id: str = Field(default="", max_length=200)  # a found job: its posting helps pick what to mention


@router.post("/read")
def read_post(body: Pasted) -> Read:
    try:
        posting, link = resolve(body.text)  # a job board link is read; LinkedIn never is (jobs/brought.py)
    except Unreadable as reason:
        raise HTTPException(status_code=400, detail=str(reason))
    except (FetchError, KeyError, IndexError, ValueError, TypeError):
        raise HTTPException(status_code=400, detail="I couldn't read that job link. Paste the post's text instead.")
    return read("", link or body.url, load_profile(), posting)


@router.post("/draft")
def draft_request(body: Ask) -> Draft:
    found = jobs_store.posting(body.job_id) if body.job_id else None
    return draft(load_profile(), body.track, body.role.strip(), body.company.strip(), body.name.strip(),
                 body.relation, body.where.strip(), f"{found.title}\n{found.description}" if found else "")
