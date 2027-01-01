"""Waiting on connection (docs/PLAN.md D45): a prepared job waits while you reach out to someone at the company.

    after_prepared(entry)   where a job goes once its resume is ready: "waiting" when you have connections at the
                            company (connections.py), else "ready"
    sent(job_id, name, now) you sent a message to `name`: the 24-hour wait starts now
    apply_now(job_id)       skip the wait: the job is Ready to apply
    release_due(now)        every waiting job whose message was sent WAIT_HOURS ago or more moves to Ready
Each raises Refused with the reason when the job isn't waiting.
"""

from datetime import datetime, timedelta

from . import connections, queue

WAIT_HOURS = 24


class Refused(Exception):
    """The job isn't waiting on a connection, with the reason."""


def after_prepared(entry: queue.Entry) -> str:
    return "waiting" if connections.at(entry.job.company) else "ready"


def _waiting(job_id: str) -> queue.Entry:
    entry = queue.get(job_id)
    if not entry or entry.status != "waiting":
        raise Refused("This job isn't waiting on a connection.")
    return entry


def sent(job_id: str, name: str, now: datetime) -> queue.Entry:
    entry = _waiting(job_id)
    entry.reached_to, entry.reached_out = name.strip()[:80], now.isoformat(timespec="minutes")
    queue.save(entry)
    return entry


def apply_now(job_id: str) -> queue.Entry:
    entry = _waiting(job_id)
    entry.status = "ready"
    queue.save(entry)
    return entry


def release_due(now: datetime) -> list[str]:
    due = [e for e in queue.entries() if e.status == "waiting" and e.reached_out
           and now - datetime.fromisoformat(e.reached_out) >= timedelta(hours=WAIT_HOURS)]
    for entry in due:
        entry.status = "ready"
        queue.save(entry)
    return [e.job.job_id for e in due]
