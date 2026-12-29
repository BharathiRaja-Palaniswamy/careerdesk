"""What CareerDesk remembers about your Discord channel, in the same SQLite file as the jobs.

    discord_cursor    per channel or thread: the last message already read, so nothing is read
                      twice, and messages sent while the laptop slept are read when it wakes
    discord_threads   one per message you started in the channel: the thread's id and when
    discord_messages  every message in those threads, yours and CareerDesk's: the conversation
                      the agent reads (the last HISTORY of them)

Only your own messages are kept, plus CareerDesk's replies; nobody else can post in the channel.
"""

from datetime import datetime

from ..jobs.store import connect

HISTORY = 20
TEXT_CAP = 20000  # a long job post is about 6,000 characters


def _tables(db) -> None:
    db.execute("CREATE TABLE IF NOT EXISTS discord_cursor (channel TEXT PRIMARY KEY, last TEXT NOT NULL)")
    db.execute("CREATE TABLE IF NOT EXISTS discord_threads (thread TEXT PRIMARY KEY, started TEXT NOT NULL)")
    db.execute("""CREATE TABLE IF NOT EXISTS discord_messages (id TEXT PRIMARY KEY, thread TEXT NOT NULL,
                  author TEXT NOT NULL, text TEXT NOT NULL, at TEXT NOT NULL)""")


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def cursor(channel: str) -> str | None:
    """The last message read in `channel`, or None the first time."""
    with connect() as db:
        _tables(db)
        row = db.execute("SELECT last FROM discord_cursor WHERE channel = ?", (channel,)).fetchone()
    return row["last"] if row else None


def move_cursor(channel: str, last: str) -> None:
    with connect() as db:
        _tables(db)
        db.execute("INSERT OR REPLACE INTO discord_cursor (channel, last) VALUES (?, ?)", (channel, last))


def add_thread(thread: str) -> None:
    with connect() as db:
        _tables(db)
        db.execute("INSERT OR IGNORE INTO discord_threads (thread, started) VALUES (?, ?)", (thread, _now()))


def recent_threads(limit: int) -> list[str]:
    """The newest threads first: the ones a reply is most likely in."""
    with connect() as db:
        _tables(db)
        rows = db.execute("SELECT thread FROM discord_threads ORDER BY started DESC, thread DESC LIMIT ?", (limit,))
        return [row["thread"] for row in rows]


def add_message(message_id: str, thread: str, author: str, text: str) -> None:
    """`author` is "you" or "careerdesk"."""
    with connect() as db:
        _tables(db)
        db.execute("INSERT OR IGNORE INTO discord_messages (id, thread, author, text, at) VALUES (?, ?, ?, ?, ?)",
                   (message_id, thread, author, text[:TEXT_CAP], _now()))


def history(thread: str) -> list[dict]:
    """The thread's last HISTORY messages, oldest first: [{"id", "author", "text"}]."""
    with connect() as db:
        _tables(db)
        rows = db.execute("SELECT id, author, text FROM discord_messages WHERE thread = ? ORDER BY CAST(id AS INTEGER) DESC "
                          "LIMIT ?", (thread, HISTORY)).fetchall()
    return [{"id": row["id"], "author": row["author"], "text": row["text"]} for row in reversed(rows)]
