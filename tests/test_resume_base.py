"""Applications start from your saved profile resume for the job's title (D32), on a copy of the sample profile."""

from careerdesk.profile import edits
from careerdesk.profile.store import load_profile, save_profile
from careerdesk.resume import base, saved
from careerdesk.resume.choose import tailor
from careerdesk.resume.generator import _codes_choice

POSTING = "Senior Frontend Engineer. React, TypeScript and design systems."


def keep_saved(title="Frontend Engineer", track="frontend", tmp=None):
    profile = load_profile()
    choice = _codes_choice(profile, title, track)
    choice.parts[0].lines = list(reversed(choice.parts[0].lines))  # your own order, not code's ranking
    pdf = saved.folder() / "x.pdf"
    pdf.parent.mkdir(parents=True, exist_ok=True)
    pdf.write_bytes(b"%PDF")
    saved.save(choice, profile, pdf, 1)
    return choice


def test_the_title_decides_which_saved_resume():
    assert base.title_for("Senior Product Engineer, Growth", "fullstack") == "Product Engineer"
    assert base.title_for("Forward Deployed Engineer", "fullstack") == "Full Stack Engineer"
    assert base.title_for("Staff AI Engineer", "ai") == "AI Engineer"
    assert base.title_for("Senior Frontend Engineer", "frontend") == "Frontend Engineer"


def test_without_a_saved_resume_it_says_so():
    version, note = base.saved_base(load_profile(), "Senior Frontend Engineer", "frontend")
    assert version is None and note.startswith("No saved Frontend Engineer resume")


def test_a_saved_resume_is_the_base_with_your_lines_in_your_order():
    choice = keep_saved()
    version, note = base.saved_base(load_profile(), "Senior Frontend Engineer", "frontend")
    assert note == "Started from your saved Frontend Engineer resume"
    made = tailor(load_profile(), "frontend", POSTING, tuple(len(j.bullets) for j in version.jobs), base=version)
    assert [b.text for b in made.version.jobs[0].bullets] == choice.parts[0].lines  # not re-ranked
    trimmed = tailor(load_profile(), "frontend", POSTING, (1,), base=version)
    assert [b.text for b in trimmed.version.jobs[0].bullets] == choice.parts[0].lines[:1]  # trimmed from the end


def test_an_older_saved_resume_is_still_used_and_says_to_rebuild():
    keep_saved()
    profile = load_profile()
    save_profile(edits.apply(profile, [edits.AddSkill(name="Storybook")]))  # your profile changed since
    version, note = base.saved_base(load_profile(), "Senior Frontend Engineer", "frontend")
    assert version is not None and "rebuild it on Profile" in note
