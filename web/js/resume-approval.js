/* Approving a customized resume (docs/PLAN.md D40): what the job popup shows while a job waits in Approve resume.

     why          what Claude found the resume needed, and which resume it started from (D32)
     new points   each missing skill (found by code) and each new line showing one (under its job), with a box to
                  tick: only ticked ones stay on the resume and join your profile; none is ticked until you do (D42)
     reworded     the summary and each line: before, then after
     left out     lines dropped to fit one page (from "What changed")
     the PDF      opens in a new tab (the app is never framed)
     Approve      sends your ticks (POST .../approve): what you ticked stays and joins your profile, the rest comes
                  off (the resume is rebuilt, no Claude call); the job is Ready to apply
     Regenerate   Claude writes it again, following your note (POST .../regenerate), at most 3 times

   Text is set as text, never HTML. */

(() => {
  const { el, outLink } = CD;
  const MAX_REGENERATIONS = 3;  // as in careerdesk/review/approval.py

  function block(title, children) {
    const box = el("section", "approve-block");
    box.append(el("h3", "approve-title", title), ...children);
    return box;
  }

  /** A row you tick: the box, a tag, the text and what it's for. */
  function tickRow(tag, text, why, ticks, key) {
    const row = el("label", "approve-new");
    const box = el("input");
    box.type = "checkbox";
    box.addEventListener("change", () => { ticks[key] = box.checked; });
    const words = el("span", "approve-new-body");
    words.append(el("span", "chip new-point", tag), el("span", "approve-new-text", text), el("span", "muted approve-new-why", why));
    row.append(box, words);
    return row;
  }

  function newPoints(entry, ticks) {
    const skills = entry.new_skills.map((s) => tickRow("Missing skill", s.name, "The posting asks for it; your profile doesn't list it",
                                                       ticks, `skill:${s.name}`));
    const lines = entry.new_lines.map((a, i) => tickRow("New line", a.text, `Under ${a.company} · shows ${a.answers}`, ticks, `line:${i}`));
    if (!skills.length && !lines.length) return null;
    return block("Tick only what you have really done", [...skills, ...lines,
      el("p", "muted small", "Ticked ones stay on the resume and are added to your profile; the rest come off.")]);
  }

  function reworded(entry) {
    if (!entry.reworded.length) return null;
    return block(`Reworded (${entry.reworded.length})`, entry.reworded.map((r) => {
      const row = el("div", "approve-diff");
      row.append(el("p", "approve-before", r.before), el("p", "approve-after", r.after));
      return row;
    }));
  }

  function leftOut(entry) {
    const out = entry.changes.filter((c) => /left out|Kept your/i.test(c));
    return out.length ? block("Left out or kept as yours", out.map((c) => el("p", "muted small", c))) : null;
  }

  async function post(url, body, button, status) {
    button.disabled = true;
    const response = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" },
                                        body: body ? JSON.stringify(body) : undefined });
    const answer = await response.json();
    if (!response.ok) { status.textContent = answer.detail || "That didn't work. Try again."; button.disabled = false; return; }
    await CD.loadReview();
  }

  function actions(entry, ticks) {
    const id = encodeURIComponent(entry.job.job_id);
    const status = el("p", "warn");
    const note = el("textarea", "approve-note");
    note.rows = 2;
    note.maxLength = 500;
    note.placeholder = "Optional note for Regenerate, e.g. \"lead with the design-system work\"";
    const approve = el("button", "btn", "Approve");
    approve.type = "button";
    approve.addEventListener("click", () => post(`/api/review/${id}/approve`, {
      lines: entry.new_lines.map((_, i) => i).filter((i) => ticks[`line:${i}`]),
      skills: entry.new_skills.map((s) => s.name).filter((name) => ticks[`skill:${name}`]),
    }, approve, status));
    const left = MAX_REGENERATIONS - entry.regenerations;
    const again = el("button", "btn ghost", left > 0 ? `Regenerate (${left} left)` : "No regenerations left");
    again.type = "button";
    again.disabled = left <= 0;
    again.addEventListener("click", () => post(`/api/review/${id}/regenerate`, { note: note.value }, again, status));
    const row = el("div", "actions");
    row.append(approve, again);
    const notNow = CD.window.buttons({ ...entry, status: "ready" });  // "Not now": out of the window, Not interested
    if (notNow) row.append(...notNow.children);
    const box = el("div", "approve-actions");
    box.append(note, row, status);
    return box;
  }

  CD.resumeApproval = (entry) => {
    const ticks = {};  // "line:0", "skill:Playwright" -> ticked; nothing is ticked until you tick it
    return [
      el("p", "approve-why", entry.fit_reason || "Claude customized your resume for this posting."),
      ...(entry.base_note ? [el("p", "muted small", entry.base_note)] : []),
      outLink("Open the PDF", `/api/review/${encodeURIComponent(entry.job.job_id)}/resume`),
      ...[newPoints(entry, ticks), reworded(entry), leftOut(entry)].filter(Boolean),
      actions(entry, ticks),
    ];
  };
})();
