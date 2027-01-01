"""The Applications window (docs/PLAN.md D39): the board fills itself, at most CAP jobs at a time.

    in_window()          the jobs in Up next, Getting ready, Ready to apply or Applying
    fill(today)          tops Up next up to CAP from your Jobs list (jobs/current.py, already in the Jobs order):
                         roles that pass your rules, not dismissed, not already queued or applied; at most
                         PER_COMPANY per company and, while there's room, at least PER_TRACK per track
    proceed(job_id)      Up next -> Getting ready: the review agent starts on it
    ignore(job_id, day)  out of the window and Not interested (it leaves Jobs too)
    next_in_line(job)    one role into Up next now, even past CAP (you asked for it)
"""

from collections import Counter
from datetime import date

from ..apply import store as applications
from ..jobs import store as jobs_store
from ..jobs.current import current
from ..jobs.listing import Job as Card
from . import agent, queue

CAP = 10
PER_COMPANY = 2
PER_TRACK = 2
TRACKS = ("frontend", "fullstack", "ai")
WINDOW_STATUSES = {"upnext", "queued", "preparing", "approve", "waiting", "ready", "attention"}


def in_window() -> list[queue.Job]:
    """Queue entries not yet applied to, plus every application still in Applying (with or without its entry)."""
    apps = applications.all_applications()
    applying = {a.job_id: a for a in apps if a.status == "filling"}
    done = {a.job_id for a in apps if a.status != "filling"}
    queued = [e.job for e in queue.entries() if e.job.job_id not in done and e.job.job_id not in applying
              and e.status in WINDOW_STATUSES]
    return queued + [queue.Job(job_id=a.job_id, company=a.company, role=a.role, track=a.track) for a in applying.values()]


def _as_job(card: Card) -> queue.Job:
    return queue.Job(job_id=card.id, company=card.company, role=card.role, track=card.track, url=card.url,
                     location=card.location, score=card.score)


def _choose(candidates: list[Card], window: list[queue.Job], room: int) -> list[Card]:
    companies = Counter(j.company.lower() for j in window)
    tracks = Counter(j.track for j in window)
    chosen: list[Card] = []

    def take(card: Card) -> None:
        chosen.append(card)
        companies[card.company.lower()] += 1
        tracks[card.track] += 1

    def allowed(card: Card) -> bool:
        return card not in chosen and companies[card.company.lower()] < PER_COMPANY
    for kind in TRACKS:  # first, at least PER_TRACK of each track
        for card in candidates:
            if len(chosen) < room and tracks[kind] < PER_TRACK and card.track == kind and allowed(card):
                take(card)
    for card in candidates:  # then the rest, in the Jobs order
        if len(chosen) < room and allowed(card):
            take(card)
    return sorted(chosen, key=candidates.index)


def fill(today: date) -> list[str]:
    """Adds roles to Up next until the window holds CAP; returns the job ids added."""
    window = in_window()
    room = CAP - len(window)
    if room <= 0:
        return []
    taken = {e.job.job_id for e in queue.entries()} | {a.job_id for a in applications.all_applications()}
    candidates = [c for c in current(today)
                  if c.fit in ("strong", "stretch") and not c.dismissed and not c.folded and c.id not in taken]
    added = _choose(candidates, window, room)
    for card in added:
        queue.add(_as_job(card), status="upnext")
    return [card.id for card in added]


def proceed(job_id: str) -> queue.Entry | None:
    entry = queue.get(job_id)
    if not entry or entry.status != "upnext":
        return entry
    entry.status = "queued"
    queue.save(entry)
    agent.wake()
    return entry


def ignore(job_id: str, today: date) -> None:
    queue.remove(job_id)
    jobs_store.dismiss(job_id, today.isoformat())


def next_in_line(job: queue.Job) -> queue.Entry:
    return queue.add(job, status="upnext")
