"""Stops a commit that would publish a secret or your data. Run by git before every commit (.githooks/pre-commit).

It looks at what is staged, never at the rest of your disk:
    files   .env (any .env.* but .env.example), key and credential files, anything under data/private/ or storage/,
            databases and PDFs: refused by name
    lines   every added line, for the shapes keys take: Anthropic, Discord bot tokens, GitHub, AWS, Google, Slack,
            private key blocks, and KEY=value lines whose value is filled in
A refusal names the file and line and what it looked like, never the secret itself.
To check by hand: python3 scripts/check_secrets.py
"""

import re
import subprocess
import sys

BLOCKED_FILES = re.compile(r"(^|/)\.env(\.(?!example$)[^/]+)?$|\.(pem|key|p12|db|sqlite3?|pdf)$|"
                           r"(^|/)(data/private|storage)/|credentials[^/]*\.json$|service[-_]account[^/]*\.json$")
KEY_SHAPES = {
    "an Anthropic API key": r"sk-ant-[A-Za-z0-9_-]{20,}",
    "a Discord bot token": r"[MNO][A-Za-z\d_-]{23,27}\.[A-Za-z\d_-]{6}\.[A-Za-z\d_-]{27,}",
    "a GitHub token": r"gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,}",
    "an AWS key": r"AKIA[0-9A-Z]{16}",
    "a Google API key": r"AIza[0-9A-Za-z_-]{35}",
    "a Slack token": r"xox[abpr]-[A-Za-z0-9-]{10,}",
    "a private key": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "a filled-in key setting": r"^[A-Z][A-Z0-9_]*(KEY|TOKEN|SECRET|PASSWORD)[A-Z0-9_]*\s*=\s*['\"]?[^\s'\"#]{8,}",
}


def staged(*args: str) -> str:
    return subprocess.run(["git", "diff", "--cached", "--no-color", *args], capture_output=True, text=True, check=True).stdout


def problems() -> list[str]:
    found = [f"{name}: this file must never be committed" for name in staged("--name-only", "--diff-filter=ACMR").split()
             if BLOCKED_FILES.search(name)]
    name, number = "", 0
    for line in staged("--unified=0").splitlines():
        if line.startswith("+++ "):
            name = line[6:] if line.startswith("+++ b/") else ""
        elif line.startswith("@@"):
            number = int(re.search(r"\+(\d+)", line).group(1)) - 1
        elif line.startswith("+") and name:
            number += 1
            for what, shape in KEY_SHAPES.items():
                if re.search(shape, line[1:]):
                    found.append(f"{name}:{number}: looks like {what}")
    return found


if __name__ == "__main__":
    found = problems()
    if found:
        print("Commit stopped: it would publish a secret or your data.\n  " + "\n  ".join(found), file=sys.stderr)
        print("Move it to .env (never committed), or unstage it (git restore --staged <file>).", file=sys.stderr)
        sys.exit(1)
