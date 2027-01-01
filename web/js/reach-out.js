/* "Reach out first" (docs/PLAN.md D41, D45): a job waiting on a connection. Your connections at the company (most
   useful first), a referral draft for the one you pick (CD.draftReferral: Claude's, checked, or the template),
   Copy message, Copy resume path (the <Company> - <Role>/<Your_Name>_Resume.pdf to attach), then "I sent it"
   (POST .../sent: Ready to apply 24 hours later) or "Apply now" (POST .../apply-now: skip the wait).
   You send it yourself on LinkedIn: this section has no LinkedIn link and CareerDesk never opens LinkedIn. */

(() => {
  const { el } = CD;
  const SHOWN = 3;

  function resumePath(entry) {
    if (!entry.resume_copy) return null;
    const row = el("div", "reach-resume");
    const copy = el("button", "btn ghost small", "Copy resume path");
    copy.type = "button";
    copy.addEventListener("click", async () => {
      try { await navigator.clipboard.writeText(entry.resume_copy); copy.textContent = "Copied"; } catch { copy.textContent = "Select and copy"; }
    });
    row.append(copy, el("code", "reach-path", entry.resume_copy));
    return row;
  }

  const WAIT_HOURS = 24;  // as in careerdesk/review/reach.py

  async function post(url, body) {
    const response = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" },
                                        body: body ? JSON.stringify(body) : undefined });
    if (response.ok) await CD.loadReview();
  }

  /** "Sent to Priya Jan 1 3:05 PM · Ready to apply Jan 2 3:05 PM", once you've reached out. */
  CD.reachStatus = (entry) => {
    if (!entry.reached_out) return "";
    const sent = new Date(entry.reached_out);
    const ready = new Date(sent.getTime() + WAIT_HOURS * 3600 * 1000);
    const when = (d) => d.toLocaleString([], { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
    return `Sent to ${entry.reached_to} ${when(sent)} · Ready to apply ${when(ready)}`;
  };

  CD.reachOut = (entry) => {
    const id = encodeURIComponent(entry.job.job_id);
    const box = el("section", "reach-out");
    box.append(el("h3", "approve-title", `Reach out first · your connections at ${entry.job.company}`));
    const people = entry.connections.flatMap((g) => g.people).slice(0, SHOWN);
    if (!people.length) {
      box.append(el("p", "muted", `You have no connections at ${entry.job.company}. Apply directly, or find people in the People tab.`));
    }
    const holder = el("div", "reach-draft");
    const list = el("ul", "reach-people");
    people.forEach((person) => {
      const row = el("li", "reach-person");
      const draft = el("button", "btn quiet small", `Draft for ${person.name.split(" ")[0]}`);
      draft.type = "button";
      draft.addEventListener("click", () => CD.draftReferral(entry.job, person, holder, { profileLink: false }));
      const sent = el("button", "btn ghost small", entry.reached_to === person.name ? "Sent ✓" : "I sent it");
      sent.type = "button";
      sent.title = `You sent ${person.name.split(" ")[0]} the message: Ready to apply ${WAIT_HOURS} hours from now`;
      sent.addEventListener("click", () => { sent.disabled = true; post(`/api/review/${id}/sent`, { name: person.name }); });
      row.append(el("strong", "", person.name), el("span", "muted", person.position), draft, sent);
      list.append(row);
    });
    box.append(list, holder);
    const path = resumePath(entry);
    if (path) box.append(el("p", "muted small", "The resume to attach (in the file picker, press Cmd+Shift+G and paste):"), path);
    const status = CD.reachStatus(entry);
    if (status) box.append(el("p", "approve-why", status));
    const skip = el("button", "btn quiet small", "Apply now");
    skip.type = "button";
    skip.title = "Skip the wait: move it to Ready to apply";
    skip.addEventListener("click", () => { skip.disabled = true; post(`/api/review/${id}/apply-now`); });
    const row = el("div", "actions");
    row.append(skip, el("span", "muted small", status ? "" : `Send a message, press I sent it, and it's Ready to apply ${WAIT_HOURS} hours later.`));
    box.append(row);
    return box;
  };
})();
