"""Claude in CareerDesk: optional, capped, and always checked by code.

    client.py       one structured call within your monthly cap (ANTHROPIC_API_KEY turns it on)
    usage.py        every call's tokens and cost; this month's total
    truth.py        text Claude wrote may claim nothing your profile and your words don't
    resume_chat.py  the resume chat: what you type, as checked edits
    routes.py       GET /api/claude: on or off, this month's spending, the cap
Without a key, or at the cap, every feature falls back to its free, code-only version.
"""
