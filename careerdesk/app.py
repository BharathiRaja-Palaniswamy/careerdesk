"""CareerDesk: a companion for a job search. It finds roles that fit you, gets
your resume ready for each, applies once you approve, and keeps track.

Run with:  .venv/bin/uvicorn careerdesk.app:app --reload --port 8100
Then open: http://127.0.0.1:8100/

It runs on your own computer only (127.0.0.1): your resume never leaves it. Never start it with
--host 0.0.0.0: that would open it to everyone on your network.

This file is the wiring: it plugs each module's routes into one app.

Routes:
  GET  /                                sends you to the app (web/app.html)
  GET  /api/profile                     the profile at a glance          (profile/routes.py)
  GET  /api/profile/versions/{track}    your resume ordered for one track
  POST /api/profile/chat, /apply, ...   the resume chat and versions
  GET  /api/jobs                        found jobs, checked and scored    (jobs/routes.py)
  POST /api/jobs/refresh                read every company's job board now
  POST /api/referral/read, /draft       a pasted job post, and a referral request to send yourself
  POST /api/apply, GET /api/applications  apply (fill the form; you submit), and the Applications board (apply/routes.py)
  GET, PUT /api/answers                 your answer bank for application forms
  POST /api/tailor, /api/tailor/pdf     your resume tailored to one posting, and its one-page PDF (resume/)
  /api/builder, /api/resumes            the resume generator and your profile resumes, one per title (resume/)
  GET  /api/claude                      Claude on or off, this month's spending, the cap (claude/)
  /api/review, /api/connections         the Applications window (Up next, Proceed) and the review agent
                                        (review/); your LinkedIn connections, from LinkedIn's export

The review agent starts with the app and works in the background, one job at a time.
The Discord inbox (discord/) starts with it too, once Discord is set up in .env.
  GET  /web/...                         the pages, their CSS and JavaScript
"""

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from . import security
from .apply.routes import router as apply_routes
from .jobs.routes import router as job_routes
from .profile.routes import router as profile_routes
from .claude.routes import router as claude_routes
from .referral.routes import router as referral_routes
from .discord import inbox as discord_inbox
from .review import agent as review_agent
from .resume.generator_routes import router as generator_routes
from .resume.polish_routes import router as polish_routes
from .resume.tailor_routes import router as tailor_routes
from .review.routes import router as review_routes

WEB = Path(__file__).resolve().parents[1] / "web"
os.umask(0o077)  # every file CareerDesk writes (database, resumes, screenshots) is readable by your account only

@asynccontextmanager
async def lifespan(_app: FastAPI):
    review_agent.start()  # the review agent works in the background while the app runs
    discord_inbox.start()  # your Discord channel is read in the background (off until it is set up)
    yield


app = FastAPI(title="CareerDesk", lifespan=lifespan)
app.middleware("http")(security.protect)  # only CareerDesk's own page may change things; never framed (security.py)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=security.HOSTS)  # only requests addressed to this computer
app.include_router(profile_routes)
app.include_router(job_routes)
app.include_router(referral_routes)
app.include_router(apply_routes)
app.include_router(tailor_routes)
app.include_router(review_routes)
app.include_router(claude_routes)
app.include_router(generator_routes)
app.include_router(polish_routes)
app.mount("/web", StaticFiles(directory=WEB), name="web")


@app.get("/", include_in_schema=False)
def home() -> RedirectResponse:
    return RedirectResponse("/web/app.html")
