/* Add a posting: paste a job link or a post's text; see your resume tailored to it, and use it.

   POST /api/tailor       the job, its fit, and the tailored resume: what changed, what it asks
                          for that you have, the gaps (careerdesk/resume/)
   POST /api/tailor/pdf   the tailored resume as a one-page PDF, downloaded
   "Prepare it" sends the job straight to Getting ready on the Applications board (you asked for it: no Up next).
   A LinkedIn link is never opened: paste its text instead. Text is shown as text, never HTML. */

(() => {
  const { el, state } = CD;
  const form = document.getElementById("paste-form");
  const box = document.getElementById("paste-text");
  const result = document.getElementById("paste-result");

  async function post(url, body) {
    const response = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    if (!response.ok) {
      const said = await response.json().catch(() => ({}));
      throw new Error(typeof said.detail === "string" ? said.detail : "That didn't work. Try again.");
    }
    return response;
  }

  async function download(text, track, button) {
    button.disabled = true;
    button.textContent = "Making the PDF…";
    try {
      const response = await post("/api/tailor/pdf", { text, track });
      const name = (response.headers.get("content-disposition") || "").match(/filename="?([^"]+)"?/);
      const link = el("a");
      link.href = URL.createObjectURL(await response.blob());
      link.download = name ? name[1] : "Resume.pdf";
      link.click();
      URL.revokeObjectURL(link.href);
      button.textContent = "Download PDF";
    } catch (failed) {
      button.textContent = failed.message;
    } finally {
      button.disabled = false;
    }
  }

  /** The job as a card for Jobs and Applications, with its text kept so Apply can tailor to it. */
  function interested(found, button) {
    const job = found.job;
    const id = `brought-${Date.now()}`;
    state.jobs.push({
      id, company: job.company, role: job.role, track: job.track, level: "senior", location: job.location,
      setup: "", posted_days: 0, seen_on: ["Added by you"], fit: job.score >= 80 ? "strong" : "stretch",
      score: job.score, similar: 0, folded: false, pay: "", skip_reason: "", why: job.why, gaps: job.gaps,
      url: job.url, description: found.description, company_score: 50, company_why: [], rank: job.score,
      h1b_filings: null, h1b_median: null, warn: null,
    });
    CD.prepareNow(state.jobs[state.jobs.length - 1]);
    button.disabled = true;
    button.textContent = "Interested: in Applications";
  }

  function show(found, text) {
    const { job, tailored } = found;
    const head = el("div", "card");
    head.append(el("p", "label", `Ready · fit ${job.score}/100`), el("h2", "", `${job.role} · ${job.company}`),
      el("p", "muted", `${job.location || "Location not given"} · your ${tailored.version.track_name} resume, tailored`));
    if (!job.yours) head.append(el("p", "warn", "This isn't one of your three tracks, but here's your best version for it."));

    const asked = el("div", "card matched");
    asked.append(el("p", "label", "Your experience it asks for"));
    (tailored.asked.length ? tailored.asked : ["Nothing specific from your skills"]).forEach((k) => asked.append(el("span", "", k)));
    if (tailored.gaps.length) asked.append(el("p", "muted", `It also asks for ${tailored.gaps.join(", ")}: not on your profile, and not added.`));

    const changes = el("div", "card");
    changes.append(el("p", "label", "What changed from your resume"));
    const list = el("ul", "why");
    (tailored.changes.length ? tailored.changes : ["Nothing: your resume already fits this posting"])
      .forEach((c) => list.append(el("li", "", c)));
    changes.append(list, el("p", "muted", "Every line is yours, word for word: only chosen and ordered."));

    const actions = el("div", "actions");
    const pdf = el("button", "btn", "Download PDF");
    const pick = el("button", "btn ghost", "Prepare it");
    [pdf, pick].forEach((b) => { b.type = "button"; });
    pdf.addEventListener("click", () => download(text, job.track, pdf));
    pick.addEventListener("click", () => interested(found, pick));
    actions.append(pdf, pick);

    const ready = el("div", "ready");
    ready.append(head, asked, changes, actions);
    result.replaceChildren(ready);
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const text = box.value.trim();
    if (!text) {
      result.replaceChildren(el("p", "muted", "Paste a job link or the post's text first."));
      return;
    }
    result.replaceChildren(el("p", "muted", "Reading it…"));
    try {
      show(await (await post("/api/tailor", { text })).json(), text);
    } catch (failed) {
      result.replaceChildren(el("p", "warn", failed.message));
    }
  });
})();
