"""Filling an application form in a browser window you can see, and stopping before Submit.

    1. A new browser window opens on the job's application page, with a fresh profile: none
       of your own browser's logins or cookies are in it.
    2. Every field on the form is matched to your answer bank by its question (fields.py);
       your resume PDF goes into the resume upload.
    3. Nothing is ever clicked: no Submit, no Next. You read the page, fix anything, and
       press Submit yourself.
    4. The window stays open until you close it. If the page then says your application
       was received, the application is marked applied; otherwise use "I submitted it".

Only application pages on Greenhouse, Lever and Ashby are opened (APPLY_HOSTS); any other
job is prepared (resume and answers) for you to apply by hand.

LinkedIn is blocked in every window CareerDesk opens (fresh_context, no_linkedin): an application page can
embed LinkedIn ("Apply with LinkedIn"), and none of it is ever loaded. These windows have none
of your logins anyway, so nothing in them can act as your LinkedIn account.
"""

import re
import threading
from pathlib import Path
from urllib.parse import urlparse

from . import store
from .answers import Answers
from .fields import answer_for, is_resume, is_resume_group, personal, pick_option

LINKEDIN_HOSTS = ("linkedin.com", "licdn.com", "lnkd.in")  # LinkedIn's pages, its scripts and images, its short links
APPLY_HOSTS = {"job-boards.greenhouse.io", "boards.greenhouse.io", "jobs.lever.co", "jobs.ashbyhq.com"}
SUBMITTED = re.compile(r"(thank you for (applying|your application)|application (has been )?(submitted|received)|"
                       r"we('ve| have) received your application)", re.I)
FILL_WAIT_SECONDS = 60  # how long Apply waits for the form to be filled before answering
_one_window = threading.Lock()  # one application window at a time

# The label of each field, as a person sees it: its own label, aria-label, or placeholder.
LABEL_JS = """el => {
  const byId = el.id && document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
  const around = el.closest('label');
  const named = el.getAttribute('aria-labelledby');
  const text = (byId && byId.innerText) || (around && around.innerText) ||
    (named && named.split(' ').map(id => (document.getElementById(id) || {}).innerText || '').join(' ')) ||
    el.getAttribute('aria-label') || el.placeholder || el.name || el.id || '';
  return text.replace(/\\s+/g, ' ').trim().slice(0, 200);
}"""


# The text of the nearest section around a field that names a document: Greenhouse's newer forms label
# the file input with its button ("Attach") and put "Resume/CV" or "Cover Letter" in the section heading.
GROUP_JS = """el => {
  let node = el.parentElement;
  for (let i = 0; node && i < 4; i++, node = node.parentElement) {
    const text = (node.innerText || '').replace(/\\s+/g, ' ').trim();
    if (/resume|résumé|\\bcv\\b|cover letter/i.test(text)) return text.slice(0, 200);
  }
  return '';
}"""


def is_linkedin(url: str) -> bool:
    """True for any address on LinkedIn's hosts, read from the parsed address (so "linkedin.com." with its
    trailing dot, or "LinkedIn.com", counts too; "…?ref=linkedin.com" on another site does not)."""
    host = (urlparse(url).hostname or "").rstrip(".").lower()
    return any(host == name or host.endswith("." + name) for name in LINKEDIN_HOSTS)


def no_linkedin(context) -> None:
    """Refuse every request to LinkedIn from this browser context: pages, scripts, images, buttons, WebSockets."""
    context.route("**/*", lambda route: route.abort() if is_linkedin(route.request.url) else route.continue_())
    context.route_web_socket(re.compile(".*"),
                             lambda ws: ws.close() if is_linkedin(ws.url) else ws.connect_to_server())


def fresh_context(browser):
    """The only way CareerDesk opens a browser context: none of your logins (a new profile), no service workers
    (they could fetch around the blocks), and LinkedIn blocked."""
    context = browser.new_context(service_workers="block")
    no_linkedin(context)
    return context


def application_url(url: str) -> str:
    """The page with the form: Lever and Ashby put it on its own page; Greenhouse on the job's page."""
    host = urlparse(url).hostname or ""
    if host == "jobs.lever.co" and not url.rstrip("/").endswith("/apply"):
        return url.rstrip("/") + "/apply"
    if host == "jobs.ashbyhq.com" and not url.rstrip("/").endswith("/application"):
        return url.split("?")[0].rstrip("/") + "/application"
    return url


def can_open(url: str) -> bool:
    parts = urlparse(url)
    return parts.scheme == "https" and parts.hostname in APPLY_HOSTS


def _fill(page, answers: Answers, resume: Path) -> tuple[list[str], list[str]]:
    filled, left, resume_done = [], [], False
    for field in page.query_selector_all("input, textarea, select"):
        kind = (field.get_attribute("type") or "").lower()
        if kind in ("hidden", "submit", "button", "checkbox", "radio") or not field.is_visible() and kind != "file":
            continue
        label = field.evaluate(LABEL_JS)
        if kind == "file":
            group = field.evaluate(GROUP_JS)
            if not resume_done and (is_resume(label) or not label or is_resume_group(group)):
                field.set_input_files(str(resume))
                filled.append(f"Resume: {resume.name}")
                resume_done = True
            else:  # another document (a cover letter): yours to add
                left.append(group.split(" Attach")[0][:60] if group else label)
            continue
        is_select = field.evaluate("el => el.tagName") == "SELECT"
        answered = field.evaluate("el => el.selectedIndex > 0") if is_select else bool(field.input_value())
        if answered:
            continue  # already has something (a dropdown's first option is its "Select…"): leave it
        found = answer_for(label, answers)
        if not found:
            if label:
                left.append(label)
            continue
        key, value = found
        if is_select:
            options = field.evaluate("el => [...el.options].map(o => o.text)")
            choice = pick_option(options, value)
            if not choice:
                left.append(label)
                continue
            field.select_option(label=choice)
        else:
            field.fill(value)
        filled.append(label)
    if not resume_done:
        left.insert(0, "Resume upload (not found on the page)")
    return filled, list(dict.fromkeys(left))


def _session(app: store.Application, answers: Answers, resume: Path, done: threading.Event, result: dict) -> None:
    from playwright.sync_api import sync_playwright

    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=False)
            page = fresh_context(browser).new_page()
            page.goto(application_url(app.url), wait_until="domcontentloaded", timeout=30000)
            try:
                page.wait_for_selector("input[type=file], input[type=email], input[name*=name i]", timeout=15000)
            except Exception:
                pass  # some forms load slowly or differently: fill what is there
            result["filled"], result["left"] = _fill(page, answers, resume)
            done.set()
            # Wait for you: watch for a "thank you" page until the window is closed.
            while browser.is_connected() and not page.is_closed():
                try:
                    if SUBMITTED.search(page.inner_text("body", timeout=2000)):
                        store.set_status(app.id, "applied")
                        break
                except Exception:
                    pass
                page.wait_for_timeout(2000)
            try:
                browser.close()
            except Exception:
                pass
    except Exception as error:  # the browser or page failed: say so, and leave the application for you
        result.setdefault("error", f"The application page couldn't be opened ({type(error).__name__}).")
        done.set()
    finally:
        _one_window.release()


def grouped(labels: list[str], answers: Answers) -> list[str]:
    """The questions your answer bank can't answer. Self-identification questions you left blank,
    and consent questions, are counted as one line each."""
    open_ones, groups = [], {}
    for label in dict.fromkeys(l for l in labels if l):
        group = personal(label)
        if group and not answer_for(label, answers):
            groups[group] = groups.get(group, 0) + 1
        elif not answer_for(label, answers):
            open_ones.append(label)
    return open_ones + [f"{group} ({n} question{'s' if n > 1 else ''}): left for you" for group, n in groups.items()]


def form_questions(url: str, answers: Answers) -> list[str]:
    """The application form's questions your answer bank can't answer, read ahead of time.
    A browser with no window opens the form and only reads it: nothing is typed or clicked."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        try:
            page = fresh_context(browser).new_page()
            page.goto(application_url(url), wait_until="domcontentloaded", timeout=30000)
            try:
                page.wait_for_selector("input[type=file], input[type=email], input[name*=name i]", timeout=15000)
            except Exception:
                pass
            return grouped([field.evaluate(LABEL_JS) for field in page.query_selector_all("input, textarea, select")
                            if (field.get_attribute("type") or "").lower() not in ("hidden", "submit", "button", "file")
                            and field.is_visible()], answers)
        finally:
            browser.close()


def open_and_fill(app: store.Application, answers: Answers, resume: Path) -> dict:
    """Open the form, fill it, and return {"filled", "left"} (or {"error"}) once it's filled.
    The window stays open, in the background, until you close it."""
    if not _one_window.acquire(blocking=False):
        return {"error": "Another application window is open. Finish or close it first."}
    done, result = threading.Event(), {}
    threading.Thread(target=_session, args=(app, answers, resume, done, result), daemon=True).start()
    if not done.wait(FILL_WAIT_SECONDS):
        return {"error": "The application page took too long to load. It's still open: fill it there."}
    return result
