"""Calling Claude, within your spending cap: one structured answer (ask), or one step of an agent (turn).

Settings (.env or the environment):
    ANTHROPIC_API_KEY             your key from console.anthropic.com; without it, Claude is off
    CAREERDESK_CLAUDE_MODEL       claude-sonnet-5-5 (default) or claude-opus-5-5
    CAREERDESK_CLAUDE_MONTHLY_CAP dollars a month, 5 by default; at the cap, Claude features pause

Every call:
  - is refused before it is made when this month's spending plus the call's most it could cost
    would pass the cap
  - ask: offers exactly one tool and is told to answer through it, so the answer is structured data
    that code checks, never free text acted on. An answer cut off at max_tokens is refused, never used. (Sonnet 5.5 and Opus 5.5 don't accept forcing a
    tool with tool_choice, so it is "auto"; an answer without the tool is refused, not guessed at.)
  - turn: offers an agent's tools; Claude only asks for them, and code runs each one
  - is capped in length (max_tokens) and time (timeout), and caches the instructions and your
    profile, so repeated calls cost less
  - is recorded with its cost (usage.py); calls go one at a time and are never retried on their own,
    so the cap check holds and every call that may be billed is counted
The key is only ever sent to Anthropic; it never appears in a log, a page or an error.
"""

import json
import threading

from ..config import setting
from . import usage

DEFAULT_MODEL = "claude-sonnet-5-5"
DEFAULT_CAP = 5.0
TIMEOUT_SECONDS = 60
CHARS_PER_TOKEN = 3  # a cautious estimate, used only to check the cap before a call
_one_call = threading.Lock()  # Claude calls one at a time, so the cap check holds (_call)


class Unavailable(Exception):
    """Claude can't be used right now, with the reason for you (no key, the cap reached, an API problem)."""


def model() -> str:
    chosen = setting("CAREERDESK_CLAUDE_MODEL") or DEFAULT_MODEL
    return chosen if chosen in usage.PRICES else DEFAULT_MODEL


def cap() -> float:
    try:
        return float(setting("CAREERDESK_CLAUDE_MONTHLY_CAP") or DEFAULT_CAP)
    except ValueError:
        return DEFAULT_CAP


def status() -> dict:
    """For the screen: whether Claude is on, the month's spending and the cap."""
    on = bool(setting("ANTHROPIC_API_KEY"))
    return {"on": on, "model": model(), "spent": round(usage.this_month(), 4), "cap": cap()}


IMAGE_CHARS = 1600 * CHARS_PER_TOKEN  # a screenshot is about 1,600 tokens once Claude scales it


def _without_images(messages: list[dict]) -> list:
    """`messages` with each image's data replaced by its size in tokens, for the cap's estimate."""
    def plain(block):
        return "x" * IMAGE_CHARS if isinstance(block, dict) and block.get("type") == "image" else block
    return [{**m, "content": [plain(b) for b in m["content"]]} if isinstance(m.get("content"), list) else m for m in messages]


def _size(request: dict) -> int:
    """Characters a request sends: instructions, conversation (screenshots counted as their tokens) and tools."""
    return len(json.dumps({**request, "messages": _without_images(request["messages"])}, default=str))


def _call(feature: str, max_tokens: int, request: dict):
    """One request to Claude: refused first when it could pass the cap; recorded with its cost.

    One call at a time (the review agent, the Discord inbox and the page can each ask at once): the check, the
    call and its record happen together, so two calls can't both pass a check meant for one. The estimate is a
    ceiling: every character sent, priced as a cache write (dearer than plain input), plus the longest answer.
    No automatic retries: every call that may be billed is recorded."""
    key = setting("ANTHROPIC_API_KEY")
    if not key:
        raise Unavailable("Claude is off: add ANTHROPIC_API_KEY to CareerDesk's .env to turn it on.")
    chosen = model()
    worst = usage.cost(chosen, 0, max_tokens, cache_write=_size(request) // CHARS_PER_TOKEN + 600)

    import anthropic  # only needed here

    with _one_call:
        spent = usage.this_month()
        if spent + worst > cap():
            raise Unavailable(f"Claude is paused: ${spent:.2f} of your ${cap():.2f} monthly cap is used.")
        client = anthropic.Anthropic(api_key=key, timeout=TIMEOUT_SECONDS, max_retries=0)
        try:
            response = client.messages.create(model=chosen, max_tokens=max_tokens, **request)
        except anthropic.AuthenticationError:
            raise Unavailable("Claude refused the API key. Check ANTHROPIC_API_KEY in .env.")
        except anthropic.RateLimitError:
            raise Unavailable("Claude is busy right now. Try again in a minute.")
        except anthropic.APIStatusError as error:  # Anthropic's own reason (it never contains the key)
            said = ((error.body or {}).get("error") or {}).get("message", "") if isinstance(error.body, dict) else ""
            raise Unavailable(f"Claude couldn't answer: {said or f'error {error.status_code}'}.")
        except anthropic.APIError:
            raise Unavailable("Claude couldn't be reached. Check your connection and try again.")
        usage.record(feature, chosen, response.usage)
        return response


def ask(feature: str, system: str, context: str, request: str, tool: dict, max_tokens: int = 1500) -> dict:
    """One call: `system` (the rules) and `context` (your profile) are cached; `request` is the
    question. Returns the tool's input. Raises Unavailable."""
    response = _call(feature, max_tokens, {
        "system": [{"type": "text", "text": f"{system}\n\nAlways answer by calling the {tool['name']} tool, exactly once."},
                   {"type": "text", "text": context, "cache_control": {"type": "ephemeral"}}],
        "messages": [{"role": "user", "content": request}],
        "tools": [tool], "tool_choice": {"type": "auto"}})
    if response.stop_reason == "max_tokens":  # a cut-off answer is incomplete: never read as a (shorter) answer
        raise Unavailable(f"Claude's answer was cut off at its length limit ({max_tokens} tokens), so it wasn't used.")
    for block in response.content:
        if block.type == "tool_use":
            return block.input
    raise Unavailable("Claude didn't give a usable answer. Try rephrasing.")


def turn(feature: str, system: str, messages: list[dict], tools: list[dict], max_tokens: int = 1500) -> list:
    """One step of a conversation where Claude may call tools (an agent's loop is in its own module).
    `system` is cached. Returns the answer's content blocks: text, and tool_use for code to run."""
    response = _call(feature, max_tokens, {
        "system": [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
        "messages": messages, "tools": tools, "tool_choice": {"type": "auto"}})
    return list(response.content)
