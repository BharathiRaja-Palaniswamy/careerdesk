"""Resume approval (D40) with a stand-in Claude: whether your resume fits as it is, new lines and skills checked
and placed, the job waiting for your approval, Approve saving the new points to your profile, Regenerate's limit."""

import pytest

from careerdesk.claude import client
from careerdesk.profile.store import load_profile
from careerdesk.resume import additions, writer
from careerdesk.resume.choose import tailor
from careerdesk.resume.rules import KEEP
from careerdesk.review import agent, approval, queue

POSTING = "Senior Frontend Engineer. React, TypeScript, Playwright testing and A/B experiments on growth funnels."


def resume():
    profile = load_profile()
    return profile, tailor(profile, "frontend", POSTING, KEEP).version


def answering(monkeypatch, answer):
    asked = {}

    def stand_in(feature, system, context, request, tool, max_tokens=1500):
        asked["request"] = request
        return answer
    monkeypatch.setattr(client, "ask", stand_in)
    return asked


def test_a_resume_that_already_fits_comes_back_unchanged_with_the_reason(monkeypatch):
    answering(monkeypatch, {"fits": True, "reason": "It already leads with React and TypeScript.", "summary": "",
                            "lines": [], "new_lines": [], "new_skills": []})
    profile, version = resume()
    wording = writer.write(version, POSTING, profile)
    assert wording.fits and wording.reason.startswith("It already") and not wording.lines and not wording.added


def test_new_lines_show_a_missing_skill_one_per_role_and_skills_come_from_code(monkeypatch):
    profile, version = resume()
    first, second = version.jobs[0].company, version.jobs[1].company
    asked = answering(monkeypatch, {"fits": False, "reason": "No testing shown.", "summary": "", "lines": [],
        "new_lines": [{"company": first, "text": "Wrote Playwright tests for the checkout flow", "skill": "Playwright"},
                      {"company": first, "text": "Added Playwright visual checks", "skill": "Playwright"},  # 2nd: same role
                      {"company": second, "text": "Built dashboards with Svelte", "skill": "Svelte"},  # not a missing skill
                      {"company": "Nowhere Inc", "text": "Did something", "skill": "Playwright"}]})  # not your job
    wording = writer.write(version, POSTING, profile, note="Lead with testing", gaps=["Playwright", "Storybook"])
    assert [a.text for a in wording.added] == ["Wrote Playwright tests for the checkout flow"]
    assert wording.added[0].answers == "Playwright" and len(wording.notes) == 3
    assert [s.name for s in wording.skills] == ["Playwright", "Storybook"]  # code's gaps, offered for your tick
    assert "Lead with testing" in asked["request"] and "Missing skills (asked in the posting" in asked["request"]
    assert "Rewrite every line given only so the whole resume reads in one voice" in writer.WRITER_RULES
    assert "Don't reword lines toward the posting" in writer.WRITER_RULES  # lines keep their own substance
    placed = writer.reworded(version, wording)
    assert placed.jobs[0].bullets[0].text.startswith("Wrote Playwright") and placed.skills[:2] == ["Playwright", "Storybook"]


def entry(monkeypatch, **made):
    """A job prepared by the agent with a stand-in resume step that returns `made`."""
    result = type("T", (), {"changes": [], "asked": [], "gaps": [], "reworded": [], "worded_by": "claude", "fits": False,
                            "fit_reason": "", "added": [], "new_skills": [], "wording": {}, **made})()
    calls = []
    def one_page(profile, track, text, path, word=None, note="", propose=False, base=None):
        calls.append(note)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"%PDF")  # the real step always writes the PDF
        return result
    monkeypatch.setattr(agent, "one_page", one_page)
    monkeypatch.setattr(agent, "still_open", lambda url: calls.append("open-check") or None)
    monkeypatch.setattr(agent, "wake", lambda: None)
    job = queue.Job(job_id="j1", company="Acme", role="Senior Frontend Engineer", track="frontend", description=POSTING)
    queue.add(job)
    agent.work_once()
    return queue.get("j1"), calls


def test_a_customized_resume_waits_for_approval_and_a_fitting_one_is_ready(monkeypatch):
    company = load_profile().jobs[0].company
    added = [additions.Added(company=company, text="Ran A/B tests on the signup funnel", answers="A/B")]
    waiting, _ = entry(monkeypatch, added=added)
    assert waiting.status == "approve" and waiting.new_lines[0]["answers"] == "A/B"
    queue.remove("j1")
    ready, _ = entry(monkeypatch, fits=True, fit_reason="Fits.")
    assert ready.status == "ready" and ready.fits
    queue.remove("j1")
    by_code, _ = entry(monkeypatch, worded_by="code", reworded=[{"before": "a", "after": "b"}])
    assert by_code.status == "ready"  # without Claude nothing was customized


def test_approve_saves_new_points_to_your_profile_once(monkeypatch):
    company = load_profile().jobs[0].company
    waiting, _ = entry(monkeypatch, added=[additions.Added(company=company, text="Ran A/B tests on the signup funnel",
                                                           answers="A/B")],
                       new_skills=[additions.NewSkill(name="Playwright")])
    approved = approval.approve("j1")
    assert approved.status == "ready" and approved.resume_copy.endswith("_Resume.pdf")
    assert "Acme - Senior Frontend Engineer" in approved.resume_copy  # the file you attach (D34)
    profile = load_profile()
    assert "Playwright" in [s.name for s in profile.skills]
    assert sum(b.text == "Ran A/B tests on the signup funnel" for j in profile.jobs for b in j.bullets) == 1
    with pytest.raises(approval.Refused, match="isn't waiting"):
        approval.approve("j1")


def test_regenerate_redoes_only_the_resume_with_your_note_at_most_three_times(monkeypatch):
    waiting, calls = entry(monkeypatch, reworded=[{"before": "a", "after": "b"}])
    for n in range(approval.MAX_REGENERATIONS):
        assert approval.regenerate("j1", f"note {n}").status == "queued"
        calls.clear()
        agent.work_once()
        assert calls == [f"note {n}"] and queue.get("j1").status == "approve"  # no open check: only the resume
    with pytest.raises(approval.Refused, match="Already written"):
        approval.regenerate("j1", "again")


def test_apply_sends_the_resume_saved_at_ready_and_never_rewrites_it(monkeypatch):
    from fastapi.testclient import TestClient
    from careerdesk.apply import routes as apply_routes
    from careerdesk.app import app
    company = load_profile().jobs[0].company
    entry(monkeypatch, added=[additions.Added(company=company, text="Ran A/B tests on the signup funnel", answers="A/B")])
    saved = approval.approve("j1").resume_copy
    monkeypatch.setattr(apply_routes, "one_page", lambda *a, **k: pytest.fail("the approved resume was rewritten"))
    sent = TestClient(app).post("/api/apply", json={"job_id": "j1", "company": "Acme", "role": "Senior Frontend Engineer",
                                                    "track": "frontend", "url": ""}).json()["application"]
    assert sent["folder"] == "Acme - Senior Frontend Engineer" and saved.endswith(f"{sent['folder']}/{sent['resume']}")


def test_only_what_you_tick_stays_and_the_resume_is_rebuilt_without_claude(monkeypatch):
    company = load_profile().jobs[0].company
    lines = [additions.Added(company=company, text="Ran A/B tests on the signup funnel", answers="A/B"),
             additions.Added(company=company, text="Wrote Playwright tests", answers="Playwright")]
    entry(monkeypatch, added=lines, new_skills=[additions.NewSkill(name="Playwright"), additions.NewSkill(name="Storybook")])
    rebuilt = []
    monkeypatch.setattr(agent, "rebuild_resume", lambda e, wording: (rebuilt.append(wording), setattr(
        e, "new_lines", [a.model_dump() for a in wording.added]), setattr(e, "new_skills", [s.model_dump() for s in wording.skills])))
    monkeypatch.setattr(client, "ask", lambda *a, **k: pytest.fail("Claude was called for a rebuild"))
    approval.approve("j1", lines=[1], skills=["Playwright"])
    assert [a.text for a in rebuilt[0].added] == ["Wrote Playwright tests"] and [s.name for s in rebuilt[0].skills] == ["Playwright"]
    profile = load_profile()
    assert "Playwright" in [s.name for s in profile.skills] and "Storybook" not in [s.name for s in profile.skills]
    texts = [b.text for j in profile.jobs for b in j.bullets]
    assert "Wrote Playwright tests" in texts and "Ran A/B tests on the signup funnel" not in texts


def test_ticking_everything_needs_no_rebuild(monkeypatch):
    company = load_profile().jobs[0].company
    entry(monkeypatch, added=[additions.Added(company=company, text="Ran A/B tests", answers="A/B")])
    monkeypatch.setattr(agent, "rebuild_resume", lambda *a: pytest.fail("rebuilt though everything was ticked"))
    assert approval.approve("j1", lines=[0], skills=[]).status == "ready"


def test_missing_skills_come_from_the_known_list_and_not_from_everyday_words():
    from careerdesk.resume.choose import tailor
    posting = "Less than two years? Go for it. We use Storybook, Chromatic and Tailwind for our design system."
    gaps = tailor(load_profile(), "frontend", posting, KEEP).gaps
    assert {"Storybook", "Chromatic", "Tailwind"} <= set(gaps) and not {"Less", "Go"} & set(gaps)
