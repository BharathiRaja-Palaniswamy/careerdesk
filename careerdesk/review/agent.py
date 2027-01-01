"""The review agent: works through the review queue in the background, one job at a time.

For each job you said Proceed to (or asked for directly), it gets everything ready, then marks it Ready:

    1. still open?   asks the job's board (Greenhouse, Lever, Ashby); a closed posting stops here
    2. resume        your resume tailored to the posting, as a one-page PDF (resume/): lines chosen
                     by code, fitted to the posting by Claude and checked (resume/writer.py), with what
                     changed, what it asks for that you have, and the gaps. When Claude says your resume
                     already fits, it's Ready; when it customized it, it waits in "approve" (D40)
    3. form          reads the application form, with no window and without typing anything, and
                     lists the questions your answer bank can't answer, so you can answer them first
    4. interview     the interview process, when the posting describes it (interview.py; no request)

Your connections at the company aren't one of its steps: they are worked out each time the queue is
read, so a new import shows on every job at once.

It is code, not a model: free, and the same every time. It never applies: Apply stays your click.

Bounded like the refresh: one job at a time, every network step with a timeout, at most
MAX_TRIES attempts per job (then "attention", with the reason), and a job is never queued twice.
"""

import threading
from pathlib import Path

from ..apply import folders
from ..apply.answers import load as load_answers
from ..apply.browser import can_open, form_questions
from ..jobs import store as jobs
from ..jobs.fetch import FetchError
from ..profile.store import load_profile
from ..referral.link import Unreadable, from_link
from ..resume.base import saved_base
from ..resume.onepage import one_page
from ..resume.writer import Wording, write
from . import queue, reach
from .interview import process as interview_process

_wake = threading.Event()
_started = threading.Lock()


def folder(job_id: str) -> Path:
    safe = "".join(c if c.isalnum() or c in "-_" else "_" for c in job_id)[:80]
    return jobs.db_path().parent / "review" / safe


def still_open(url: str) -> bool | None:
    """True or False when the job's board can say; None when it isn't a board CareerDesk reads."""
    if not can_open(url):
        return None
    try:
        from_link(url)
        return True
    except Unreadable as reason:
        return False if "isn't open" in str(reason) else None
    except FetchError as error:
        return False if str(error).endswith(": 404") else None
    except (KeyError, IndexError, ValueError, TypeError):
        return None


def prepare(entry: queue.Entry) -> queue.Entry:
    """Run every step for one job. Raises when a step fails; work() counts the tries."""
    job = entry.job

    def step(name: str) -> None:
        entry.step = name
        queue.save(entry)

    posting = _posting(entry)
    if entry.redo_resume:  # Regenerate: only the resume again
        step("Writing your resume again")
        entry.status = _resume(entry, posting)
        entry.redo_resume, entry.step = False, ""
        return _ready(entry)

    step("Checking the posting is still open")
    entry.still_open = still_open(job.url)
    if entry.still_open is False:
        entry.status, entry.step = "closed", ""
        return entry

    step("Tailoring your resume")
    after = _resume(entry, posting)

    if can_open(job.url):
        step("Reading the application form")
        entry.questions = form_questions(job.url, load_answers())

    entry.interview = interview_process(posting or "")
    entry.status, entry.step, entry.problem = after, "", ""
    return _ready(entry)


def _ready(entry: queue.Entry) -> queue.Entry:
    """A prepared job waits on a connection when you have one there, else is Ready (D45); either way its resume is
    saved as the file you attach and Apply sends (D41)."""
    if entry.status == "ready":
        entry.status = reach.after_prepared(entry)
        job = entry.job
        entry.resume_copy = folders.resume_copy(entry.resume, job.company, job.role, load_profile().name)
    return entry


def _posting(entry: queue.Entry) -> str:
    found = jobs.posting(entry.job.job_id)
    return f"{found.title}\n{found.description}" if found else entry.job.description


def rebuild_resume(entry: queue.Entry, wording: Wording) -> None:
    """The resume made again from stored wording (no Claude call): after you untick new lines or skills (D42)."""
    _resume(entry, _posting(entry), word=lambda *args, **kwargs: wording)


def _resume(entry: queue.Entry, posting: str, word=None) -> str:
    """The resume step. Returns the status once every step is done: "approve" when Claude customized the resume
    (it waits for your approval, D40), else "ready"."""
    job = entry.job
    path = folder(job.job_id) / "resume.pdf"
    profile = load_profile()
    base, entry.base_note = saved_base(profile, job.role, job.track)
    made = one_page(profile, job.track, posting or job.role, path, word=word or write, note=entry.note,
                    propose=True, base=base)
    entry.resume, entry.changes, entry.asked, entry.gaps = str(path), made.changes, made.asked, made.gaps
    entry.reworded, entry.worded_by = made.reworded, made.worded_by
    entry.fits, entry.fit_reason = made.fits, made.fit_reason
    entry.new_lines = [a.model_dump() for a in made.added]
    entry.new_skills = [s.model_dump() for s in made.new_skills]
    entry.wording = made.wording
    customized = made.worded_by == "claude" and not made.fits and bool(made.reworded or made.added or made.new_skills)
    return "approve" if customized else "ready"


def work_once() -> bool:
    """Prepare the next queued job, if any. Returns whether there was one."""
    entry = queue.next_queued()
    if not entry:
        return False
    entry.status, entry.tries = "preparing", entry.tries + 1
    queue.save(entry)
    try:
        prepare(entry)
    except Exception as error:  # any failure: try again later, up to MAX_TRIES, then ask for your attention
        entry.status = "attention" if entry.tries >= queue.MAX_TRIES else "queued"
        entry.problem = f"{entry.step or 'Preparing'} didn't work ({type(error).__name__})."
        entry.step = ""
    queue.save(entry)
    return True


def _run() -> None:
    queue.resume_stuck()
    while True:
        while work_once():
            pass
        _wake.wait(timeout=60)  # sleep until a job is added (or a minute passes)
        _wake.clear()


def start() -> None:
    """Start the agent once, in the background (called when the app starts)."""
    if _started.acquire(blocking=False):
        threading.Thread(target=_run, name="review-agent", daemon=True).start()


def wake() -> None:
    """A job was added: work on it now."""
    _wake.set()
