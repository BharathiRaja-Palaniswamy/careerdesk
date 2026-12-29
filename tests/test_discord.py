"""The Discord inbox, against a stand-in Discord: nothing here reaches the internet."""

import pytest
from fastapi.testclient import TestClient

from careerdesk.app import app
from careerdesk.discord import api, images, inbox, store
from careerdesk.review import agent

CHANNEL, OWNER = "100", "7"
RECEIVED = "Got it."


def got_it(thread):
    return RECEIVED


class StandIn:
    """A tiny Discord: channels hold messages; every request is recorded."""

    def __init__(self):
        self.posted = {CHANNEL: []}
        self.calls = []
        self.next_id = 1000

    def say(self, where: str, text: str, author: str = OWNER, bot: bool = False, kind: int = 0) -> str:
        self.next_id += 1
        self.posted.setdefault(where, []).append(
            {"id": str(self.next_id), "content": text, "type": kind, "author": {"id": author, "bot": bot}})
        return str(self.next_id)

    def __call__(self, method, path, body):
        self.calls.append((method, path, body))
        parts = path.split("?")[0].split("/")
        if method == "GET":
            found = self.posted.get(parts[2], [])
            if "after=" in path:
                after = int(path.split("after=")[1].split("&")[0])
                return list(reversed([m for m in found if int(m["id"]) > after]))  # Discord: newest first
            return list(reversed(found))[:1]
        if path.endswith("/threads"):
            thread = parts[4]  # a thread started on a message has the message's id
            self.posted.setdefault(thread, [])
            return {"id": thread}
        if method == "POST":
            return {"id": self.say(parts[2], body["content"], author="bot", bot=True)}
        return None


@pytest.fixture
def discord():
    standin = StandIn()
    standin.say(CHANNEL, "an old message, from before CareerDesk read the channel")
    inbox.check(CHANNEL, OWNER, respond=got_it, request=standin)  # the first check only notes where to start
    return standin


def test_the_first_check_reads_nothing_old(discord):
    assert not any(method == "POST" for method, _, _ in discord.calls)


def test_your_share_gets_a_thread_a_tick_and_an_answer_there(discord):
    first = discord.say(CHANNEL, "Senior Frontend Engineer\nAcme · Remote")
    assert inbox.check(CHANNEL, OWNER, respond=got_it, request=discord) == 1
    assert ("POST", f"/channels/{CHANNEL}/messages/{first}/threads",
            {"name": "Senior Frontend Engineer Acme · Remote", "auto_archive_duration": 10080}) in discord.calls
    assert any(m == "PUT" and "/reactions/" in p for m, p, _ in discord.calls)
    assert [m["content"] for m in discord.posted[first]] == [RECEIVED]
    assert [(h["author"], h["text"]) for h in store.history(first)] == [
        ("you", "Senior Frontend Engineer\nAcme · Remote"), ("careerdesk", RECEIVED)]


def test_a_reply_in_the_thread_is_answered_there_and_nothing_twice(discord):
    first = discord.say(CHANNEL, "I'm interested in Stripe")
    inbox.check(CHANNEL, OWNER, respond=got_it, request=discord)
    discord.say(first, "remote only")
    assert inbox.check(CHANNEL, OWNER, respond=got_it, request=discord) == 1
    assert [h["author"] for h in store.history(first)] == ["you", "careerdesk", "you", "careerdesk"]
    assert inbox.check(CHANNEL, OWNER, respond=got_it, request=discord) == 0  # read once: never answered again


def test_only_you_are_listened_to(discord):
    discord.say(CHANNEL, "someone else", author="8")
    discord.say(CHANNEL, "another bot", author="9", bot=True)
    discord.say(CHANNEL, "", kind=18)  # Discord's "started a thread" notice
    assert inbox.check(CHANNEL, OWNER, respond=got_it, request=discord) == 0
    assert not any(path.endswith("/threads") for _, path, _ in discord.calls)


def test_a_failed_answer_still_answers(discord):
    first = discord.say(CHANNEL, "a job")

    def broken(thread):
        raise RuntimeError("the agent broke")

    inbox.check(CHANNEL, OWNER, respond=broken, request=discord)
    assert discord.posted[first][-1]["content"] == inbox.TROUBLE


def test_replies_never_ping_anyone_and_fit_discord(discord):
    first = discord.say(CHANNEL, "a job")
    inbox.check(CHANNEL, OWNER, respond=lambda thread: "@everyone " + "x" * 3000, request=discord)
    body = next(b for m, p, b in discord.calls if m == "POST" and p == f"/channels/{first}/messages")
    assert body["allowed_mentions"] == {"parse": []} and len(body["content"]) == api.MAX_MESSAGE


def test_a_screenshot_is_kept_with_your_message_and_noted(discord, monkeypatch):
    monkeypatch.setattr(api, "download", lambda url: (b"\x89PNG", "image/png"))
    first = discord.say(CHANNEL, "I find this")
    discord.posted[CHANNEL][-1]["attachments"] = [{"url": "https://cdn.discordapp.com/attachments/1/2/shot.png"}]
    inbox.check(CHANNEL, OWNER, respond=got_it, request=discord)
    assert store.history(first)[0]["text"] == "I find this\n[screenshot attached]"
    assert list(images.folder().glob(f"{first}-0.png"))


def test_attachments_come_only_from_discords_file_servers_and_only_images():
    for url in ("https://evil.example/shot.png", "http://cdn.discordapp.com/a.png", "https://www.linkedin.com/x.png"):
        with pytest.raises(api.DiscordError, match="not a Discord attachment"):
            api.download(url)


def test_a_redirect_is_refused_so_the_token_never_travels():
    with pytest.raises(api.DiscordError, match="redirect"):
        api._NoRedirects().redirect_request(None, None, 302, "Found", {}, "https://elsewhere.example/")


def test_off_until_set_up():
    assert inbox.settings() is None and inbox.start() is False
    with pytest.raises(api.DiscordError):
        api.call("GET", "/users/@me")  # no token: refused before any request


def test_review_keeps_where_a_job_came_from(monkeypatch):
    monkeypatch.setattr(agent, "wake", lambda: None)
    job = {"job_id": "brought-d", "company": "Acme", "role": "Senior Engineer", "track": "frontend", "source": "discord"}
    client = TestClient(app)
    assert client.post("/api/review", json=job).json()["job"]["source"] == "discord"
    assert client.get("/api/review").json()[0]["job"]["source"] == "discord"


def test_only_this_computer_is_answered():
    client = TestClient(app)
    assert client.get("/api/review", headers={"Host": "evil.example"}).status_code == 400
    assert client.get("/api/review", headers={"Host": "127.0.0.1:8100"}).status_code == 200


def test_a_job_board_redirect_elsewhere_is_refused():
    from careerdesk.jobs import fetch
    request = type("R", (), {"full_url": "https://boards-api.greenhouse.io/v1/boards/x/jobs"})()
    with pytest.raises(fetch.FetchError, match="refused a redirect"):
        fetch._AllowedRedirects().redirect_request(request, None, 302, "Found", {}, "https://www.linkedin.com/jobs")
