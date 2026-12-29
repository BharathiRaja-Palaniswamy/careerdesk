/* ReachPeople (wireframe): who to reach out to for one job, opened from a job card or a job's popup.

   CareerDesk never searches or scrapes LinkedIn, and never sends a message: LinkedIn's
   terms forbid both. It suggests who to look for, builds links that open LinkedIn's own
   people search (you browse it yourself, signed in as you), drafts a note under
   LinkedIn's 300-character limit for you to copy and send, and keeps the contacts you save.

   Your warm paths (past companies, schools) come from your profile: GET /api/profile/versions/{track}.
   The note is a template in this mock; later it is drafted by a model from your real experience. */

(() => {
  const { el, state, json } = CD;
  const dialog = document.getElementById("reach");
  const body = document.getElementById("reach-body");
  const NOTE_LIMIT = 300;  // LinkedIn's limit for a connection note
  const MANAGER = { frontend: "Engineering Manager, Frontend", fullstack: "Engineering Manager", ai: "Engineering Manager, AI" };
  const WORK = { frontend: "building customer-facing React products", fullstack: "building products end to end",
                 ai: "shipping LLM features in production" };

  /** A link that opens LinkedIn's people search with these words. Nothing is fetched by CareerDesk. */
  function search(label, words) {
    const link = el("a", "search-link", label);
    link.href = `https://www.linkedin.com/search/results/people/?keywords=${encodeURIComponent(words)}`;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    return link;
  }

  function section(title, ...children) {
    const box = el("section", "reach-section");
    box.append(el("h3", "", title), ...children);
    return box;
  }

  function lookFor(job) {
    const list = el("ul", "reach-list");
    [[`Hiring manager: ${MANAGER[job.track]}`, `${MANAGER[job.track]} ${job.company}`],
     ["Recruiter for engineering", `Technical Recruiter ${job.company}`],
     [`Engineers on the team: ${job.role}`, `${job.role} ${job.company}`]]
      .forEach(([label, words]) => { const li = el("li"); li.append(search(label, words)); list.append(li); });
    return section("Who to look for", list);
  }

  function warmPaths(job, profile) {
    const list = el("ul", "reach-list");
    const pasts = [...new Set(profile.jobs.map((j) => j.company))];
    const schools = profile.education.map((e) => e.school);
    pasts.forEach((past) => { const li = el("li"); li.append(search(`Worked at ${past}`, `${job.company} ${past}`)); list.append(li); });
    schools.forEach((school) => { const li = el("li"); li.append(search(`Studied at ${school}`, `${job.company} ${school}`)); list.append(li); });
    return section("Your warm paths first", el("p", "muted", "People there who share a past company or school with you."), list);
  }

  function note(job, profile) {
    const now = profile.jobs[0];
    const text = el("textarea", "note-text");
    text.rows = 5;
    text.maxLength = NOTE_LIMIT;
    text.value = `Hi [name], I saw the ${job.role} role at ${job.company}. I'm a ${now.title} at ${now.company}, `
      + `${WORK[job.track]}. I'd love to hear how your team works. Open to a quick chat?`;
    const count = el("span", "muted");
    const fit = () => { count.textContent = `${text.value.length} / ${NOTE_LIMIT}`; };
    text.addEventListener("input", fit);
    fit();
    const copy = el("button", "btn ghost", "Copy note");
    copy.type = "button";
    copy.addEventListener("click", async () => {
      try { await navigator.clipboard.writeText(text.value); copy.textContent = "Copied"; } catch { copy.textContent = "Select and copy"; }
    });
    const row = el("div", "actions");
    row.append(copy, count);
    return section("A note to send", el("p", "muted", "Edit it, put their name in, and send it yourself on LinkedIn."), text, row);
  }

  function contacts(job) {
    const saved = state.contacts[job.id] || [];
    const list = el("ul", "reach-list");
    saved.forEach((c) => list.append(el("li", "", `${c.name} · ${c.how} · saved ${c.when}`)));
    const form = el("form", "contact-form");
    const name = el("input");
    const how = el("input");
    name.placeholder = "Name";
    how.placeholder = "Who they are (e.g. EM, ex-Northwind)";
    name.maxLength = how.maxLength = 100;
    const save = el("button", "btn", "Save");
    save.type = "submit";
    form.append(name, how, save);
    form.addEventListener("submit", (event) => {
      event.preventDefault();
      if (!name.value.trim()) return;
      state.contacts[job.id] = [...saved, { name: name.value.trim(), how: how.value.trim() || "contact", when: "today" }];
      CD.changed();
      open(job);
    });
    return section("People you reached", saved.length ? list : el("p", "muted", "No one saved yet."), form);
  }

  async function open(job) {
    document.getElementById("reach-title").textContent = `${job.role} · ${job.company}`;
    if (!dialog.open) dialog.showModal();
    try {
      const profile = await json(`/api/profile/versions/${job.track}`);
      body.replaceChildren(lookFor(job), warmPaths(job, profile), note(job, profile), contacts(job));
    } catch (failed) {
      body.replaceChildren(el("p", "muted", failed.message));
    }
  }

  document.getElementById("reach-close").addEventListener("click", () => dialog.close());
  CD.reach = open;
})();
