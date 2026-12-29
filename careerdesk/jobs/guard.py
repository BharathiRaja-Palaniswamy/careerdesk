"""What keeps a refresh bounded: it can't run twice at once, too often, or make endless requests.

    one at a time    a second refresh while one is running is refused
    not too often    a refresh within MIN_GAP_SECONDS of the last one is refused
    request budget   each refresh may make at most `budget` requests in total; past that, every
                     further request fails at once, so a mistake can't turn into a flood
    no recursion     discovery adds companies, and reading a company's board never discovers more,
                     so one refresh can't feed itself (see refresh.py)
    per-source caps  Remotive at most 4 fetches a day; Adzuna 8 searches; HN 4 requests;
                     at most MAX_PROBES company names tried (discover.py)
"""

import threading
import time

from .fetch import FetchError

MIN_GAP_SECONDS = 120
_running = threading.Lock()
_last_start = 0.0


class Busy(Exception):
    """A refresh that can't start now, with the reason."""


def start() -> None:
    """Claim the refresh, or raise Busy. Call finish() when it's done."""
    global _last_start
    if not _running.acquire(blocking=False):
        raise Busy("A refresh is already running.")
    wait = MIN_GAP_SECONDS - (time.monotonic() - _last_start)
    if _last_start and wait > 0:
        _running.release()
        raise Busy(f"Refreshed moments ago. Try again in {int(wait) + 1} seconds.")
    _last_start = time.monotonic()


def finish() -> None:
    _running.release()


class Budget:
    """A `get` that allows at most `limit` requests, then refuses every further one."""

    def __init__(self, get, limit: int):
        self.get, self.limit, self.used = get, limit, 0
        self.lock = threading.Lock()

    def __call__(self, url: str):
        with self.lock:
            if self.used >= self.limit:
                raise FetchError("request budget for this refresh used up")
            self.used += 1
        return self.get(url)
