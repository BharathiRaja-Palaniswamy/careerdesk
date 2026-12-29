"""Settings, from the environment or from a .env file in the project folder (never committed).

    ADZUNA_APP_ID, ADZUNA_APP_KEY   your Adzuna developer key (developer.adzuna.com); without
                                    them, Adzuna is simply not searched
    DISCORD_BOT_TOKEN, DISCORD_CHANNEL_ID, DISCORD_OWNER_ID
                                    CareerDesk's Discord bot, your #careerdesk channel and your
                                    own Discord user id (docs/discord.md); without them, the
                                    Discord inbox is off

Keys are only ever read here and sent to the service they belong to. They are never
written to a log, a page or an error message.
"""

import os
from pathlib import Path

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


def _env_file() -> dict[str, str]:
    """KEY=value lines from .env; blank lines and # comments are skipped."""
    if not ENV_FILE.exists():
        return {}
    values = {}
    for line in ENV_FILE.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def setting(name: str) -> str:
    """A setting: the environment first, then .env; "" when neither has it."""
    return os.getenv(name) or _env_file().get(name, "")
