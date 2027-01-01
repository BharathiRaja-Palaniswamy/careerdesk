"""Module 4, apply: matching questions to answers, filling a form without submitting, applications."""

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from careerdesk.app import app
from careerdesk.apply import browser, store
from careerdesk.apply.answers import Answers, load
from careerdesk.apply.fields import answer_for, pick_option
from careerdesk.profile.store import load_profile

client = TestClient(app)
ME = Answers(first_name="Alex", last_name="Rivera", email="alex@example.com", phone="555-010-0199",
             city="San Francisco, CA", linkedin="https://linkedin.com/in/alex", needs_sponsorship="Yes")


@pytest.fixture(autouse=True)
def database(monkeypatch, tmp_path):
    monkeypatch.setenv("CAREERDESK_DB", str(tmp_path / "test.db"))


@pytest.mark.parametrize("label, expected", [
    ("First Name *", ("first_name", "Alex")), ("Last name", ("last_name", "Rivera")), ("Name", ("full_name", "Alex Rivera")),
    ("Email", ("email", "alex@example.com")), ("Phone", ("phone", "555-010-0199")),
    ("LinkedIn Profile", ("linkedin", "https://linkedin.com/in/alex")),
    ("Will you now or in the future require visa sponsorship?", ("needs_sponsorship", "Yes")),
    ("Current location", ("city", "San Francisco, CA")),
    ("Why do you want to work here?", None),  # never guessed
    ("GitHub", None),  # no answer given: left for you
])
def test_questions_are_matched_to_your_answers(label, expected):
    assert answer_for(label, ME) == expected


def test_a_choice_is_picked_only_when_an_option_says_your_answer():
    assert pick_option(["Select...", "Yes, I will", "No"], "Yes") == "Yes, I will"
    assert pick_option(["Select...", "Maybe"], "Yes") is None


def test_the_last_word_of_your_name_is_the_last_name(monkeypatch):
    from careerdesk.apply import answers as bank
    monkeypatch.setattr(bank, "load_profile", lambda: load_profile().model_copy(update={"name": "Mary Ann Lee"}))
    monkeypatch.setattr(bank, "_path", lambda: Path(os.environ["CAREERDESK_DB"]).parent / "answers.json")
    made = bank.load()
    assert (made.first_name, made.last_name) == ("Mary Ann", "Lee")


def test_the_answer_bank_starts_from_your_profile():
    answers = load()
    assert (answers.first_name, answers.last_name, answers.needs_sponsorship) == ("Alex", "Rivera", "No")


def test_only_job_board_forms_are_opened_and_lever_and_ashby_go_to_their_form_page():
    assert browser.can_open("https://job-boards.greenhouse.io/stripe/jobs/1")
    assert not browser.can_open("https://www.linkedin.com/jobs/view/1") and not browser.can_open("http://jobs.lever.co/a/b")
    assert browser.application_url("https://jobs.lever.co/acme/abc") == "https://jobs.lever.co/acme/abc/apply"
    assert browser.application_url("https://jobs.ashbyhq.com/acme/j1?src=x") == "https://jobs.ashbyhq.com/acme/j1/application"


def test_a_form_is_filled_and_nothing_is_submitted(tmp_path):
    """A real form, in a headless browser: fields filled, resume attached, unknown questions left, Submit untouched."""
    from playwright.sync_api import sync_playwright

    resume = tmp_path / "Alex_Resume.pdf"
    resume.write_bytes(b"%PDF-1.4 test")
    form = """<form onsubmit="document.title='SUBMITTED'; return false">
      <label for="f">First Name</label><input id="f">
      <label>Last Name <input name="last"></label>
      <input aria-label="Email" type="email">
      <label for="r">Resume/CV</label><input id="r" type="file">
      <label for="s">Will you require sponsorship?</label><select id="s"><option>Select</option><option>Yes</option><option>No</option></select>
      <label for="w">Why us?</label><textarea id="w"></textarea>
      <button type="submit">Submit application</button></form>"""
    with sync_playwright() as playwright:
        page = playwright.chromium.launch().new_page()
        page.set_content(form)
        filled, left = browser._fill(page, ME, resume)
        assert page.input_value("#f") == "Alex" and page.input_value("[name=last]") == "Rivera"
        assert page.eval_on_selector("#s", "el => el.value") == "Yes"
        assert page.eval_on_selector("#r", "el => el.files[0].name") == "Alex_Resume.pdf"
        assert left == ["Why us?"]
        assert page.title() != "SUBMITTED"  # nothing was submitted


def test_a_greenhouse_style_upload_labelled_attach_gets_the_resume(tmp_path):
    """Greenhouse's newer forms: the file input's label is its button ("Attach"); the heading says Resume/CV."""
    from playwright.sync_api import sync_playwright

    resume = tmp_path / "Alex_Resume.pdf"
    resume.write_bytes(b"%PDF-1.4 test")
    form = """<form>
      <div class="file-upload"><div class="label">Resume/CV*</div>
        <div><label for="r" class="button">Attach</label><input id="r" type="file" style="display:none"></div></div>
      <div class="file-upload"><div class="label">Cover Letter</div>
        <div><label for="c" class="button">Attach</label><input id="c" type="file" style="display:none"></div></div>
    </form>"""
    with sync_playwright() as playwright:
        page = playwright.chromium.launch().new_page()
        page.set_content(form)
        filled, left = browser._fill(page, ME, resume)
        assert page.eval_on_selector("#r", "el => el.files[0].name") == "Alex_Resume.pdf"
        assert page.eval_on_selector("#c", "el => el.files.length") == 0
        assert filled == ["Resume: Alex_Resume.pdf"] and left == ["Cover Letter"]


def test_apply_makes_the_resume_and_records_the_application(monkeypatch):
    monkeypatch.setattr("careerdesk.apply.routes.make_pdf", lambda version, path: (path.parent.mkdir(parents=True, exist_ok=True), path.write_bytes(b"%PDF"), path)[2])
    monkeypatch.setattr("careerdesk.apply.routes.open_and_fill", lambda app, answers, resume: {"filled": ["Email"], "left": ["Why us?"]})
    job = {"job_id": "greenhouse:acme:1", "company": "Acme", "role": "Senior Frontend Engineer", "track": "frontend",
           "url": "https://job-boards.greenhouse.io/acme/jobs/1"}
    done = client.post("/api/apply", json=job).json()
    app = done["application"]
    assert done["opened"] and app["status"] == "filling" and app["left"] == ["Why us?"]
    assert app["resume"] == "Alex_Rivera_Resume.pdf"  # what a recruiter sees: no company in it
    assert app["folder"] == "Acme - Senior Frontend Engineer"  # where you find it
    assert client.get(f"/api/apply/{app['id']}/resume").content == b"%PDF"
    again = client.post("/api/apply", json=job).json()["application"]
    assert again["folder"] == "Acme - Senior Frontend Engineer (2)"  # the same role twice: its own folder
    client.post(f"/api/apply/{again['id']}/status", json={"status": "closed"})

    assert client.post(f"/api/apply/{app['id']}/status", json={"status": "applied"}).json()["applied"]
    assert client.post(f"/api/apply/{app['id']}/status", json={"status": "hired!"}).status_code == 422
    assert sorted(a["status"] for a in client.get("/api/applications").json()) == ["applied", "closed"]


def test_a_job_without_a_job_board_form_is_prepared_not_opened(monkeypatch):
    monkeypatch.setattr("careerdesk.apply.routes.make_pdf", lambda version, path: path)
    monkeypatch.setattr("careerdesk.apply.routes.open_and_fill", lambda *a: pytest.fail("no window for this job"))
    done = client.post("/api/apply", json={"job_id": "pasted-1", "company": "Acme", "role": "AI Engineer", "track": "ai",
                                           "url": "https://www.linkedin.com/jobs/view/1"}).json()
    assert not done["opened"] and "apply on the company's page" in done["application"]["note"]


def test_self_identification_is_answered_only_with_what_you_gave_and_consent_never():
    from careerdesk.apply.browser import grouped
    labels = ["What gender identity do you most closely identify with?", "Are you a veteran?", "Country*",
              "By selecting \"I agree\", I accept the privacy policy", "Why us?", "Please provide your current (or most recent) company"]
    me = ME.model_copy(update={"current_company": "Northwind"})
    assert answer_for("What gender identity do you most closely identify with?", me) is None  # blank: left for you
    assert grouped(labels, me) == ["Why us?", "Voluntary self-identification (2 questions): left for you",
                                    "Consent (1 question): left for you"]
    given = me.model_copy(update={"gender": "Male", "veteran": "No"})
    assert answer_for("What gender identity do you most closely identify with?", given) == ("gender", "Male")
    assert answer_for("Are you a person of transgender experience?", given) is None  # not given: never guessed
    assert grouped(labels, given) == ["Why us?", "Consent (1 question): left for you"]


def test_folder_names_are_readable_and_safe_on_any_disk():
    from careerdesk.resume.rules import file_name, folder_name
    assert file_name("Mary Ann Lee") == "Mary_Ann_Lee_Resume.pdf"
    assert folder_name("OpenAI", "Applied AI Engineer, Mid-Market Enterprise") == "OpenAI - Applied AI Engineer, Mid-Market Enterprise"
    assert folder_name("A/B Co", "Engineer: Platform*") == "A B Co - Engineer Platform"
    assert folder_name("..", "") == "-"


def test_a_choice_group_is_one_question_not_each_option():
    from careerdesk.apply.fields import form_labels
    fields = [{"kind": "text", "name": "why", "label": "Why us?", "question": ""},
              {"kind": "radio", "name": "sponsor", "label": "Yes", "question": "Will you require visa sponsorship?"},
              {"kind": "radio", "name": "sponsor", "label": "No", "question": "Will you require visa sponsorship?"},
              {"kind": "checkbox", "name": "stack", "label": "React", "question": "Which have you used?"},
              {"kind": "checkbox", "name": "stack", "label": "Vue", "question": "Which have you used?"},
              {"kind": "checkbox", "name": "consent", "label": "I agree to the privacy policy", "question": "x"},
              {"kind": "radio", "name": "remote", "label": "Yes", "question": ""}]
    labels, choices = form_labels(fields)
    assert labels == ["Why us?"]
    assert choices == ["Will you require visa sponsorship?", "Which have you used?", "I agree to the privacy policy",
                       "remote"]  # no group question found: its name


def test_every_choice_question_is_left_for_you_even_one_your_answers_cover():
    from careerdesk.apply.browser import grouped
    choices = ["Will you require visa sponsorship?", "I agree to the privacy policy"]
    assert answer_for("Will you require visa sponsorship?", ME) is not None  # your answer bank covers it...
    assert grouped(["Why us?"], ME, choices) == ["Why us?", "Will you require visa sponsorship?",  # ...but no one ticks it
                                                 "Consent (1 question): left for you"]
