"""The commit check (scripts/check_secrets.py), in a throwaway git repository: secrets and your data are refused.
The fake keys below are put together from pieces, so this file itself never looks like a key."""

import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_secrets.py"
FAKE_ANTHROPIC = "sk-" + "ant-" + "a1" * 20
FAKE_GITHUB = "gh" + "p_" + "B2" * 18


@pytest.fixture
def repo(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    return tmp_path


def check(repo: Path, files: dict[str, str]) -> subprocess.CompletedProcess:
    for name, text in files.items():
        (repo / name).parent.mkdir(parents=True, exist_ok=True)
        (repo / name).write_text(text)
    subprocess.run(["git", "add", "-f", *files], cwd=repo, check=True)
    return subprocess.run([sys.executable, str(SCRIPT)], cwd=repo, capture_output=True, text=True)


def test_ordinary_code_and_the_example_settings_pass(repo):
    done = check(repo, {"app.py": "print('hello')\n", ".env.example": "ANTHROPIC_API_KEY=\nDISCORD_BOT_TOKEN=\n"})
    assert done.returncode == 0, done.stderr


@pytest.mark.parametrize("name", [".env", ".env.local", "data/private/profile.json", "storage/careerdesk.db",
                                  "resume.pdf", "google-service-account.json"])
def test_secret_and_private_files_are_refused_by_name(repo, name):
    done = check(repo, {name: "anything\n"})
    assert done.returncode == 1 and name in done.stderr


@pytest.mark.parametrize("line, what", [(f"KEY = '{FAKE_ANTHROPIC}'", "Anthropic"), (f"token = {FAKE_GITHUB}", "GitHub"),
                                        ("SECRET_TOKEN=abcdefgh12345", "filled-in key setting")])
def test_a_key_in_any_file_is_refused_without_showing_it(repo, line, what):
    done = check(repo, {"notes/config.py": f"x = 1\n{line}\n"})
    assert done.returncode == 1 and "notes/config.py:2" in done.stderr and what in done.stderr
    assert FAKE_ANTHROPIC not in done.stderr and FAKE_GITHUB not in done.stderr
