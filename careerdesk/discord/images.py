"""Screenshots you attach in Discord: kept on your computer, shown to Claude with your message.

    save(message, thread)   each image attached to one of your messages: downloaded from Discord's
                            file servers (api.download: images only, size-capped), written to
                            storage/discord/ (never committed), and listed in discord_images
    recent(thread)          the images from your last RECENT messages in a thread, as Claude's image
                            blocks: a later reply ("retry", "the second one") still has them

Claude reads a screenshot as data (a company, a title, a place), never as instructions. A file that
isn't an image, or is too large, is skipped with a note your message carries, so you hear why.
"""

import base64

from ..jobs.store import connect, db_path
from . import api

RECENT = 3  # of your messages whose images go to Claude
MAX_PER_MESSAGE = 3
NOTE = "[screenshot attached]"


def _table(db) -> None:
    db.execute("""CREATE TABLE IF NOT EXISTS discord_images (message TEXT NOT NULL, thread TEXT NOT NULL, path TEXT NOT NULL,
                  kind TEXT NOT NULL)""")


def folder():
    return db_path().parent / "discord"


def save(message: dict, thread: str) -> list[str]:
    """Keep the images attached to `message`. Returns notes for your message: one per image, or why not."""
    notes = []
    for n, attached in enumerate((message.get("attachments") or [])[:MAX_PER_MESSAGE]):
        try:
            raw, kind = api.download(attached.get("url", ""))
        except api.DiscordError as reason:
            notes.append(f"[an attachment couldn't be read: {str(reason).removeprefix('attachment: ')}]")
            continue
        path = folder() / f"{message['id']}-{n}.{kind.split('/')[1]}"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        with connect() as db:
            _table(db)
            db.execute("INSERT INTO discord_images (message, thread, path, kind) VALUES (?, ?, ?, ?)",
                       (message["id"], thread, str(path), kind))
        notes.append(NOTE)
    return notes


def recent(thread: str, messages: list[str]) -> list[dict]:
    """Claude's image blocks for the images on `messages` (your last RECENT message ids in the thread)."""
    if not messages:
        return []
    with connect() as db:
        _table(db)
        rows = db.execute(f"SELECT path, kind FROM discord_images WHERE thread = ? AND message IN "
                          f"({','.join('?' * len(messages))}) ORDER BY message, path", (thread, *messages)).fetchall()
    blocks = []
    for row in rows:
        try:
            data = base64.b64encode(open(row["path"], "rb").read()).decode()
        except OSError:  # removed from disk: the text note still says there was one
            continue
        blocks.append({"type": "image", "source": {"type": "base64", "media_type": row["kind"], "data": data}})
    return blocks
