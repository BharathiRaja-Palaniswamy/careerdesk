"""Matching an application form's questions to your answers, by the words of each question.

A form field is described by its label (or, when it has none, its placeholder, name or id).
The first pattern that matches says which answer goes there. A field nothing matches is
left empty and listed for you: CareerDesk never guesses an answer.

Yes/no questions (work authorization, sponsorship) are answered only when the field is a
plain choice whose options include your answer's word; custom dropdowns are left for you.

Two kinds of questions are personal, and grouped so the list of open questions stays short (PERSONAL):
    voluntary self-identification   answered only with what you gave in your answer bank
                                    (SELF_ID); a blank one is left for you, never guessed
    consent                         "I agree", privacy policies, terms: never answered, yours alone to accept
"""

import re

from .answers import Answers

# (answer, the words a question uses for it). Order matters: "first name" before "name".
QUESTIONS = [
    ("first_name", r"\b(first|given|preferred first)\s*name\b"),
    ("last_name", r"\b(last|family)\s*name\b|\bsurname\b"),
    ("full_name", r"^\s*(full\s*|legal\s*|your\s*)?name\s*\*?\s*$"),
    ("email", r"\be-?mail\b"),
    ("phone", r"\b(phone|mobile|cell)\b"),
    ("linkedin", r"linkedin"),
    ("github", r"github"),
    ("website", r"\b(website|portfolio|personal site|blog)\b"),
    ("current_company", r"current\W*(or most recent\W*)?(company|employer)|most recent\W*(company|employer)"),
    ("country", r"^\W*country\b"),
    ("how_heard", r"how did you (hear|find|learn)"),
    ("needs_sponsorship", r"sponsor"),
    ("authorized_to_work", r"authori[sz]ed to work|legally (able|eligible) to work|work authori[sz]ation"),
    ("city", r"\b(current location|location|city|where are you (located|based))\b"),
]


PERSONAL = [
    ("Voluntary self-identification", re.compile(r"gender|transgender|sexual orientation|ethnicit|\brace\b|"
                                                 r"hispanic|latino|disabilit|veteran|military|pronoun", re.I)),
    ("Consent", re.compile(r"\bi agree\b|privacy (policy|notice)|consent|terms (and|&) conditions|acknowledge", re.I)),
]


def personal(label: str) -> str:
    """The group a question belongs to when it is only ever yours to answer, else ""."""
    return next((group for group, words in PERSONAL if words.search(label)), "")


# Self-identification questions, by their words (order matters: "transgender" before "gender").
SELF_ID = [
    ("transgender", r"transgender"),
    ("orientation", r"sexual orientation"),
    ("gender", r"gender"),
    ("disability", r"disabilit"),
    ("veteran", r"veteran|military"),
    ("ethnicity", r"ethnicit|\brace\b|hispanic|latino"),
]


def answer_for(label: str, answers: Answers) -> tuple[str, str] | None:
    """(which answer, its value) for a question labelled `label`, or None when there is no answer for it."""
    group = personal(label)
    if group == "Consent":
        return None  # never answered for you
    if group:  # self-identification: only what you gave
        key = next((k for k, words in SELF_ID if re.search(words, label, re.I)), None)
        value = getattr(answers, key) if key else ""
        return (key, value) if value else None
    for key, words in QUESTIONS:
        if re.search(words, label, re.I):
            value = f"{answers.first_name} {answers.last_name}".strip() if key == "full_name" else getattr(answers, key)
            return (key, value) if value else None
    return None


def is_resume(label: str) -> bool:
    return bool(re.search(r"\b(resume|résumé|cv)\b", label, re.I))


def is_resume_group(text: str) -> bool:
    """True when a section's text is about the resume: it names it before any cover letter."""
    resume = re.search(r"\b(resume|résumé|cv)\b", text, re.I)
    cover = re.search(r"cover letter", text, re.I)
    return bool(resume) and (not cover or resume.start() < cover.start())


def pick_option(options: list[str], value: str) -> str | None:
    """The option whose text starts with `value` ("Yes" picks "Yes, I am authorized"), or None."""
    for option in options:
        if option.strip().lower().startswith(value.strip().lower()):
            return option
    return None


def form_labels(fields: list[dict]) -> tuple[list[str], list[str]]:
    """(text fields' labels, choice questions) on a form, from what the reader saw of each field ({kind, name, label,
    question}: browser.FIELD_JS). A radio group, or a group of checkboxes sharing a name, is one question: the
    question its group asks, not each option's label ("Yes", "No"). A lone checkbox ("I agree to the privacy
    policy") is a choice question by its own label. CareerDesk never ticks a choice for you, so every choice
    question is yours to answer on the form."""
    names = [f["name"] for f in fields if f["kind"] == "checkbox" and f["name"]]
    labels, choices, seen = [], [], set()
    for f in fields:
        if f["kind"] not in ("radio", "checkbox"):
            labels.append(f["label"])
        elif f["kind"] == "checkbox" and not (f["name"] and names.count(f["name"]) > 1):
            choices.append(f["label"])
        elif f["name"] not in seen:
            seen.add(f["name"])
            choices.append(f["question"] or f["name"])
    return labels, choices
