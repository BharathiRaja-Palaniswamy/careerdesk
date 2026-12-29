"""One message of yours being answered: the state its tools share while Claude works on it."""

from datetime import date

from ..jobs.fetch import get_json
from ..jobs.sources import Get


class Session:
    """One message of yours being answered: its thread, and how many jobs it queued so far."""

    def __init__(self, thread: str, get: Get = get_json, today: date | None = None):
        self.thread, self.get, self.today, self.queued = thread, get, today or date.today(), 0
