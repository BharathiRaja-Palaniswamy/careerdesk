"""Tests run on a copy of the made-up sample profile, never on yours, and never change the sample itself.
They never read .env either, so no test can reach Claude (or any keyed service: Tavily too) with your key."""

import shutil

import pytest

from careerdesk import config
from careerdesk.discord import api as discord_api
from careerdesk.jobs import fetch
from careerdesk.jobs import guard
from careerdesk.profile.store import SAMPLE
from careerdesk.trending import tavily


@pytest.fixture(autouse=True)
def sample_profile(monkeypatch, tmp_path):
    copy = tmp_path / "profile.json"
    shutil.copy(SAMPLE, copy)
    monkeypatch.setenv("CAREERDESK_PROFILE", str(copy))
    monkeypatch.setattr(guard, "_last_start", 0.0)  # each test may refresh, whatever ran before it
    monkeypatch.setattr(config, "_env_file", lambda: {})  # your .env (and its keys) is never read in tests
    for key in ("ANTHROPIC_API_KEY", "ADZUNA_APP_ID", "ADZUNA_APP_KEY", "DISCORD_BOT_TOKEN", "DISCORD_CHANNEL_ID",
                "DISCORD_OWNER_ID", "TAVILY_API_KEY", "FINNHUB_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("CAREERDESK_DB", str(tmp_path / "test.db"))
    monkeypatch.setattr(discord_api, "_open", _no_internet)  # no test can reach Discord or a job board,
    monkeypatch.setattr(fetch, "_open", _no_internet)  # whatever it calls
    monkeypatch.setattr(tavily, "_open", _no_internet)  # nor Tavily
    return copy


def _no_internet(request, timeout=None):
    raise AssertionError(f"a test tried to reach {request.full_url}")


@pytest.fixture
def requests_made(monkeypatch):
    """Every request a job-board fetch tried to make, recorded (and refused): a test asserts there were none."""
    made = []

    def record(request, timeout=None):
        made.append(request.full_url)
        raise AssertionError("refused in tests")

    monkeypatch.setattr(fetch, "_open", record)
    return made
