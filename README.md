# CareerDesk

A job-search companion that runs on your own computer. It finds recent roles that fit you on companies' own
job boards, gets a one-page resume ready for each, fills the application form in a window you can see (you
press Submit), and tracks every application on a board, from getting ready to an offer.

- **Your data stays yours.** Your profile, answers, applications, resumes and keys live in `data/private/`,
  `storage/` and `.env`, which are never committed. Until you add your own profile, a made-up sample is used.
- **Nothing to host.** The app listens on 127.0.0.1 only. An optional Discord bot lets you share jobs from your
  phone; the laptop asks Discord for messages, nothing connects in (`docs/discord.md`).
- **LinkedIn is never read or automated.** Jobs come from Greenhouse, Lever and Ashby's public APIs, HN
  "Who is hiring?", Remotive and (with a free key) Adzuna.
- **Claude is optional and capped.** With an Anthropic key, Claude fits resumes to a posting (a summary for it,
  every line in one voice and checked against your profile, new points only with your approval), drafts referral
  messages and runs the Discord agent, within a monthly cap you set.

## Run it

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m playwright install chromium
cp .env.example .env              # fill in only what you use; every key is optional
git config core.hooksPath .githooks   # refuse any commit that holds a key or your data
.venv/bin/uvicorn careerdesk.app:app --reload --port 8100
```

Open http://127.0.0.1:8100/. Tests: `.venv/bin/python -m pytest -q` (offline: no test reaches the internet).

How it is built, and every decision behind it: `docs/PLAN.md`.
