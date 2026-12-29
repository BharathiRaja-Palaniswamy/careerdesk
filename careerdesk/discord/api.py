"""Talking to Discord: the only file that does, and the only host it may ask is discord.com.

CareerDesk acts as a bot (its own Discord account, made in the Developer Portal), never as you.
The laptop asks Discord for new messages; nothing on the internet connects to the laptop, so
there is nothing to host.

    messages(channel, after)        new messages in a channel or thread, oldest first
    latest(channel)                 the newest message's id (where reading starts the first time)
    start_thread(channel, message)  a thread on one of your messages: that job's conversation
    send(channel, text)             a message from CareerDesk (cut to Discord's 2,000 characters)
    react(channel, message)         a ✅ on your message: "got it"
    download(url)                   a screenshot you attached, from Discord's file servers only

Every request is HTTPS, has a timeout and a size cap, and never follows a redirect: the bot token
goes to discord.com only, and only to the address asked for. Attachments are fetched from
cdn.discordapp.com or media.discordapp.net without the token. An error names only the route and
the HTTP status: the token never appears in an error or a log.
"""

import json
import urllib.request
from typing import Callable
from urllib.parse import quote, urlparse

from ..config import setting

HOST = "https://discord.com/api/v10"
TIMEOUT_SECONDS = 15
MAX_BYTES = 2 * 1024 * 1024
MAX_MESSAGE = 2000  # Discord's limit for one message
FILE_HOSTS = {"cdn.discordapp.com", "media.discordapp.net"}  # where attachments are stored
IMAGE_TYPES = {"image/png", "image/jpeg", "image/webp", "image/gif"}  # the kinds Claude reads
MAX_IMAGE = 3_750_000  # bytes: Claude takes up to 5 MB once base64-encoded
USER_AGENT = "DiscordBot (CareerDesk, 0.1)"  # the form Discord asks bots to use

# One request: (method, path, body) -> the JSON Discord answered with. Tests pass a stand-in.
Call = Callable[[str, str, dict | None], object]


class DiscordError(Exception):
    """Discord couldn't be reached or refused, with the route and status only."""


class _NoRedirects(urllib.request.HTTPRedirectHandler):
    """A redirect is refused, never followed: following one would carry the token to another address."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise DiscordError(f"refused a redirect ({code})")


_open = urllib.request.build_opener(_NoRedirects).open


def call(method: str, path: str, body: dict | None = None):
    """One request to Discord's API, signed with the bot token."""
    token = setting("DISCORD_BOT_TOKEN")
    if not token:
        raise DiscordError("Discord is off: no DISCORD_BOT_TOKEN in .env.")
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(f"{HOST}{path}", data=data, method=method, headers={
        "Authorization": f"Bot {token}", "User-Agent": USER_AGENT, "Content-Type": "application/json"})
    route = path.split("?")[0]
    try:
        with _open(request, timeout=TIMEOUT_SECONDS) as response:
            raw = response.read(MAX_BYTES + 1)
    except Exception as error:  # network, HTTP status, timeout, a redirect
        raise DiscordError(f"{method} {route}: {getattr(error, 'code', type(error).__name__)}") from None
    if len(raw) > MAX_BYTES:
        raise DiscordError(f"{method} {route}: response too large")
    return json.loads(raw) if raw else None


def messages(channel: str, after: str, limit: int, request: Call = call) -> list[dict]:
    """Messages posted after `after`, oldest first (Discord's ids grow with time)."""
    found = request("GET", f"/channels/{channel}/messages?after={after}&limit={limit}", None) or []
    return sorted(found, key=lambda m: int(m["id"]))


def latest(channel: str, request: Call = call) -> str:
    """The newest message's id, or "0" when the channel is empty."""
    found = request("GET", f"/channels/{channel}/messages?limit=1", None) or []
    return found[0]["id"] if found else "0"


def start_thread(channel: str, message: str, name: str, request: Call = call) -> str:
    """A thread on `message`; Discord gives it the message's id. Kept a week after the last reply."""
    made = request("POST", f"/channels/{channel}/messages/{message}/threads",
                   {"name": name[:100] or "Job", "auto_archive_duration": 10080})
    return made["id"]


def send(channel: str, text: str, request: Call = call) -> str:
    """Post `text`, as plain text (mentions are switched off, so nothing can ping anyone)."""
    sent = request("POST", f"/channels/{channel}/messages",
                   {"content": text[:MAX_MESSAGE], "allowed_mentions": {"parse": []}})
    return sent["id"]


def react(channel: str, message: str, request: Call = call) -> None:
    request("PUT", f"/channels/{channel}/messages/{message}/reactions/{quote('✅')}/@me", None)


def download(url: str) -> tuple[bytes, str]:
    """(the image's bytes, its type), from Discord's file servers only. Raises DiscordError."""
    parts = urlparse(url)
    if parts.scheme != "https" or parts.hostname not in FILE_HOSTS:
        raise DiscordError("not a Discord attachment")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})  # no token: these links are signed
    try:
        with _open(request, timeout=TIMEOUT_SECONDS) as response:
            kind = response.headers.get_content_type()
            raw = response.read(MAX_IMAGE + 1)
    except Exception as error:
        raise DiscordError(f"attachment: {getattr(error, 'code', type(error).__name__)}") from None
    if kind not in IMAGE_TYPES:
        raise DiscordError(f"attachment: not an image ({kind})")
    if len(raw) > MAX_IMAGE:
        raise DiscordError("attachment: too large")
    return raw, kind
