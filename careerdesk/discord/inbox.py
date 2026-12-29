"""The Discord inbox: reads your #careerdesk channel in the background and answers in a thread.

Every POLL_SECONDS, while the app runs:

    1. the channel   each new message of yours starts a thread on it (one thread per job you
                     share), gets a ✅, and is answered in that thread; screenshots you attach are
                     kept with it (images.py)
    2. threads       each new reply of yours in one of them is answered there

    3. Ready news    a job you queued from here that is now ready (or closed) is told in its thread

`respond(thread)` writes each answer from the thread's conversation: the Discord agent (agent.py),
which finds the job and queues it.

Only DISCORD_OWNER_ID is listened to: anyone else's message, and every bot's (CareerDesk's own
replies too), is skipped. The first time, reading starts from now: older messages are left alone.

A message is marked read before it is answered: if Discord fails halfway, that message is saved
but not answered (send it again), and nothing is ever answered twice.

Bounded: at most MAX_PER_CHECK messages per channel per check, the newest RECENT_THREADS threads,
a timeout on every request, and a pause after Discord fails, so a problem never turns into a loop.
"""

import logging
import threading
import time
from typing import Callable

from ..config import setting
from . import agent, api, images, ready, store

POLL_SECONDS = 20
PAUSE_AFTER_ERROR = 60
MAX_PER_CHECK = 20
RECENT_THREADS = 10
SPOKEN = {0, 19}  # Discord message types: a plain message and a reply (not joins, pins or thread notices)
TROUBLE = "Something went wrong while answering. Your message is saved; send it again in a minute."

Respond = Callable[[str], str]
log = logging.getLogger("careerdesk.discord")  # shown in the Terminal running CareerDesk
_started = threading.Lock()


def settings() -> tuple[str, str] | None:
    """(channel, owner) when Discord is set up, else None (the inbox stays off)."""
    channel, owner = setting("DISCORD_CHANNEL_ID"), setting("DISCORD_OWNER_ID")
    return (channel, owner) if setting("DISCORD_BOT_TOKEN") and channel and owner else None


def _yours(message: dict, owner: str) -> bool:
    author = message.get("author") or {}
    return author.get("id") == owner and not author.get("bot") and message.get("type", 0) in SPOKEN


def _name(text: str) -> str:
    """The thread's name: the start of your message on one line ("Hello I am interested in Joining GeniusAi…")."""
    words = " ".join(text.split())
    return (words if len(words) <= 60 else words[:60].rsplit(" ", 1)[0] + "…") or "Job"


def _keep(message: dict, thread: str) -> None:
    """Your message in the thread's conversation, with a note for each screenshot attached (images.py)."""
    notes = images.save(message, thread)
    store.add_message(message["id"], thread, "you", "\n".join([message.get("content", ""), *notes]).strip())


def _new(where: str, request: api.Call) -> list[dict]:
    """New messages in a channel or thread; the first time, none (reading starts from now)."""
    last = store.cursor(where)
    if last is None:
        store.move_cursor(where, api.latest(where, request))
        return []
    return api.messages(where, last, MAX_PER_CHECK, request)


def _answer(thread: str, respond: Respond, request: api.Call) -> None:
    try:
        reply = respond(thread)
    except Exception:  # whatever went wrong, you get an answer, never silence; the Terminal gets the cause
        log.exception("Answering thread %s failed", thread)
        reply = TROUBLE
    sent = api.send(thread, reply, request)
    store.add_message(sent, thread, "careerdesk", reply)


def check(channel: str, owner: str, respond: Respond = agent.respond, request: api.Call = api.call) -> int:
    """Read and answer once. Returns how many of your messages were answered."""
    answered = 0
    for message in _new(channel, request):
        store.move_cursor(channel, message["id"])  # one at a time: a failure stops here, never repeats a message
        if not _yours(message, owner):
            continue
        text = message.get("content", "") or ("Screenshot" if message.get("attachments") else "")
        thread = api.start_thread(channel, message["id"], _name(text), request)
        api.react(channel, message["id"], request)
        store.add_thread(thread)
        store.move_cursor(thread, message["id"])  # the thread's own messages come after the one it started on
        _keep(message, thread)
        _answer(thread, respond, request)
        answered += 1
    for thread in store.recent_threads(RECENT_THREADS):
        for message in _new(thread, request):
            store.move_cursor(thread, message["id"])
            if _yours(message, owner):
                _keep(message, thread)
                _answer(thread, respond, request)
                answered += 1
    ready.tell(request)
    return answered


def _run(channel: str, owner: str, respond: Respond) -> None:
    while True:
        try:
            check(channel, owner, respond)
            time.sleep(POLL_SECONDS)
        except Exception as error:  # Discord unreachable or refusing: try again later (the reason holds no token)
            log.warning("Reading Discord failed (%s); trying again in %s s", error, PAUSE_AFTER_ERROR)
            time.sleep(PAUSE_AFTER_ERROR)


def start(respond: Respond = agent.respond) -> bool:
    """Start the inbox once, in the background, when Discord is set up. Returns whether it started."""
    found = settings()
    if not found or not _started.acquire(blocking=False):
        return False
    threading.Thread(target=_run, args=(*found, respond), name="discord-inbox", daemon=True).start()
    return True
