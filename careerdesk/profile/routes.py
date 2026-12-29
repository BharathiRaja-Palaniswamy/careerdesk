"""The profile's routes.

    GET  /api/profile                           the profile at a glance (versions.summary)
    GET  /api/profile/facts                     everything in it, for the Profile page's cards (facts.py)
    GET  /api/profile/versions/{track}          your resume ordered for one track: frontend, fullstack or ai
    POST /api/profile/chat      {"message"}     proposed edits for what you typed; nothing changes yet.
                                                With Claude on, Claude reads plain requests (claude/resume_chat.py);
                                                otherwise, or at the cap, the fixed commands (understand.py)
    POST /api/profile/apply     {"edits","note"} apply them; the result is saved as a new version
    GET  /api/profile/history                   every saved version, newest first
    GET  /api/profile/history/{n}/{track}       an old version's resume, to look at
    POST /api/profile/history/{n}/restore       make an old version current again (saved as a new one)
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from . import history
from .edits import Edit, EditError, apply
from .facts import Facts, facts
from .model import Track
from .store import load_profile
from ..claude import client as claude
from ..claude import resume_chat
from .understand import Proposal, understand
from .versions import Summary, Version, summary, version

router = APIRouter(prefix="/api/profile")


class Message(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class Change(BaseModel):
    edits: list[Edit] = Field(min_length=1, max_length=20)
    note: str = Field(min_length=1, max_length=200)


@router.get("")
def profile_summary() -> Summary:
    return summary(load_profile())


@router.get("/facts")
def profile_facts() -> Facts:
    return facts(load_profile())


@router.get("/versions/{track}")
def profile_version(track: Track) -> Version:
    """An unknown track is refused by FastAPI (422), since `track` is one of three words."""
    return version(load_profile(), track)


@router.post("/chat")
def chat(body: Message) -> Proposal:
    """What the edits would do, tried on a copy first: an edit that can't apply is told now, not at Apply."""
    try:
        return resume_chat.understand(body.message, load_profile())  # Claude, every edit checked by code
    except claude.Unavailable as reason:
        proposal = understand(body.message)  # the fixed commands
        if not proposal.edits:
            return Proposal(reply=f"{reason} Meanwhile: {proposal.reply}", edits=[], changes=[])
    try:
        apply(load_profile(), proposal.edits)
    except EditError as reason:
        return Proposal(reply=f"I can't make that change: {reason}", edits=[], changes=[])
    return proposal


@router.post("/apply")
def apply_change(body: Change) -> history.Saved:
    try:
        changed = apply(load_profile(), body.edits)
    except EditError as reason:
        raise HTTPException(status_code=409, detail=str(reason))
    return history.save(changed, body.note)


@router.get("/history")
def saved_versions() -> list[history.Saved]:
    return history.versions()


@router.get("/history/{number}/{track}")
def old_version(number: int, track: Track) -> Version:
    try:
        return version(history.read(number), track)
    except FileNotFoundError as reason:
        raise HTTPException(status_code=404, detail=str(reason))


@router.post("/history/{number}/restore")
def restore(number: int) -> history.Saved:
    try:
        return history.restore(number)
    except FileNotFoundError as reason:
        raise HTTPException(status_code=404, detail=str(reason))
