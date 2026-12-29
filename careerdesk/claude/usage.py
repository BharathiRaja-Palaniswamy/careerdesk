"""What CareerDesk has spent on Claude, call by call, and the monthly cap.

Every call is recorded with its tokens and its cost, worked out from Anthropic's published
prices (PRICES, per million tokens; from platform.claude.com/docs/en/about-claude/pricing,
checked Dec 2026). The month's total is compared with your cap before every call.

This is the soft limit. The hard limit is at Anthropic: prepaid credits with auto-reload off,
so the most you can ever spend is what you prepaid.
"""

from datetime import datetime

from ..jobs.store import connect

# Dollars per million tokens: input, output, cache write (5 minutes), cache read.
PRICES = {
    "claude-sonnet-5-5": (2.00, 10.00, 2.50, 0.10),
    "claude-opus-5-5": (4.00, 20.00, 5.00, 0.20),
    "claude-haiku-4-5-20251001": (1.00, 5.00, 1.25, 0.10),
}


def _table(db) -> None:
    db.execute("""CREATE TABLE IF NOT EXISTS claude_usage (at TEXT NOT NULL, month TEXT NOT NULL, feature TEXT NOT NULL,
                  model TEXT NOT NULL, input INTEGER, output INTEGER, cache_write INTEGER, cache_read INTEGER, cost REAL)""")


def cost(model: str, input_tokens: int, output_tokens: int, cache_write: int = 0, cache_read: int = 0) -> float:
    price_in, price_out, price_write, price_read = PRICES[model]
    return (input_tokens * price_in + output_tokens * price_out + cache_write * price_write
            + cache_read * price_read) / 1_000_000


def record(feature: str, model: str, usage) -> float:
    """Save one call's usage (the SDK's `response.usage`); returns its cost in dollars."""
    write = getattr(usage, "cache_creation_input_tokens", 0) or 0
    read = getattr(usage, "cache_read_input_tokens", 0) or 0
    spent = cost(model, usage.input_tokens, usage.output_tokens, write, read)
    now = datetime.now()
    with connect() as db:
        _table(db)
        db.execute("INSERT INTO claude_usage VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                   (now.isoformat(timespec="seconds"), now.strftime("%Y-%m"), feature, model,
                    usage.input_tokens, usage.output_tokens, write, read, spent))
    return spent


def this_month() -> float:
    """Dollars spent on Claude so far this month."""
    with connect() as db:
        _table(db)
        row = db.execute("SELECT COALESCE(SUM(cost), 0) FROM claude_usage WHERE month = ?",
                         (datetime.now().strftime("%Y-%m"),)).fetchone()
    return float(row[0])
