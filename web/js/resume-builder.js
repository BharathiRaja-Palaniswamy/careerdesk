/* Resume generator (Profile › Resumes): a resume for a title, from points you pick, saved as that title's resume.

   POST /api/builder/draft  your profile's lines for the title; ticked: what you kept last time, else code's choice
   POST /api/builder/save   build it and keep it (resume-list.js shows it, to preview and download)

   1. pick a title: Frontend, Full Stack, Product or AI Engineer, or type your own (and say its kind)
   2. the summary for the title, yours to edit or have Claude write (builder-polish.js, D43)
   3. tick and order skills and points, add your own (builder-points.js); polish them into one voice
   4. Save resume: a note when it runs over one page

   CD.resumeBuilder.open(title, track) starts it on a title (Edit or Rebuild on a resume card). */

(() => {
  const { el } = CD;
  const TITLES = ["Frontend Engineer", "Full Stack Engineer", "Product Engineer", "AI Engineer"];
  const KINDS = { frontend: "Frontend", fullstack: "Full-stack", ai: "AI" };
  const MAX_SKILLS = 16;
  let draft = null;
  let skills = new Set();
  let note = "";
  let loading = "";  // the title being loaded: nothing can be saved until its points arrive
  let root = null;

  async function post(url, body) {
    const response = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    if (!response.ok) {
      const data = await response.json().catch(() => ({}));
      throw new Error(typeof data.detail === "string" ? data.detail : "That didn't work. Try again.");
    }
    return response;
  }

  async function open(title, track) {
    note = "";
    loading = title;
    draft = null;
    draw();
    try {
      draft = await (await post("/api/builder/draft", { title, track })).json();
      skills = new Set(draft.chosen_skills.slice(0, MAX_SKILLS));
    } catch (failed) {
      note = failed.message;
    }
    loading = "";
    draw();
  }

  function titles() {
    const row = el("div", "builder-titles");
    TITLES.forEach((t) => {
      const b = el("button", `tab${(draft && draft.title === t) || loading === t ? " now" : ""}`, t);
      b.type = "button";
      b.addEventListener("click", () => open(t));
      row.append(b);
    });
    const custom = el("form", "builder-custom");
    const input = el("input");
    input.placeholder = "Or type a title";
    input.maxLength = 80;
    const kind = el("select");
    Object.entries(KINDS).forEach(([value, name]) => { const o = el("option", "", name); o.value = value; kind.append(o); });
    kind.setAttribute("aria-label", "Kind of role");
    const go = el("button", "btn ghost", "Use");
    custom.append(input, kind, go);
    custom.addEventListener("submit", (event) => { event.preventDefault(); if (input.value.trim()) open(input.value.trim(), kind.value); });
    row.append(custom);
    return row;
  }

  function skillChips() {
    const box = el("section", "card");
    box.append(el("p", "label", `Skills (${skills.size} of ${draft.skills.length})`));
    const chips = el("div", "chips");
    draft.skills.forEach((name) => {
      const chip = el("button", `chip pick${skills.has(name) ? " on" : ""}`, name);
      chip.type = "button";
      chip.setAttribute("aria-pressed", String(skills.has(name)));
      chip.addEventListener("click", () => { skills.has(name) ? skills.delete(name) : skills.add(name); draw(); });
      chips.append(chip);
    });
    box.append(chips);
    return box;
  }

  async function saveResume(button) {
    button.disabled = true;
    note = "Saving…";
    draw();
    try {
      const kept = await (await post("/api/builder/save", {
        title: draft.title, track: draft.track, summary: draft.summary, skills: draft.skills.filter((s) => skills.has(s)),
        parts: draft.parts.map((p) => ({ kind: p.kind, index: p.index, lines: p.lines.filter((l) => l.picked).map((l) => l.text) })),
      })).json();
      note = kept.pages > 1 ? `Saved, but it runs to ${kept.pages} pages: untick a few points and save again.`
        : "Saved: one page. It's in your resumes above.";
      CD.resumeList.reload();
    } catch (failed) {
      note = failed.message;
    }
    draw();
  }

  function draw() {
    if (!root) return;
    const parts = [titles()];
    if (loading) {
      parts.push(el("p", "muted", `Loading ${loading}…`));
    } else if (draft) {
      const build = el("button", "btn", "Save resume");
      build.type = "button";
      build.addEventListener("click", () => saveResume(build));
      const actions = el("div", "actions builder-actions");
      actions.append(build, el("p", "muted", note));
      parts.push(CD.builderSummary(draft), skillChips(), ...draft.parts.map((p) => CD.builderPart(p, draw, draft.track)),
        CD.builderPolish(draft, draw), actions);
    } else if (note) {
      parts.push(el("p", "warn", note));
    } else {
      parts.push(el("p", "muted", "Pick a title to start: the points that fit it are ticked for you."));
    }
    root.replaceChildren(...parts);
  }

  /** The generator, as one node the Profile page shows under your resumes. Keeps your picks while the page redraws. */
  CD.resumeBuilder = () => {
    root = root || el("div", "builder");
    draw();
    return root;
  };
  CD.resumeBuilder.open = (title, track) => {
    open(title, track);
    root?.scrollIntoView({ behavior: "smooth", block: "start" });
  };
})();
