"""GET /api/claude: whether Claude is on, this month's spending and the cap (for the screen)."""

from fastapi import APIRouter

from . import client

router = APIRouter(prefix="/api/claude")


@router.get("")
def claude_status() -> dict:
    return client.status()
