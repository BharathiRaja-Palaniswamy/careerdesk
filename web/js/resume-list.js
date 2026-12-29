/* Your profile resumes (Profile › Resumes): one card per title you saved with the generator.

   GET    /api/resumes                    newest first; stale ones say your profile has new facts
   GET    /api/resumes/{slug}/pdf         Preview (opens in a new tab); ?download=true downloads it
   DELETE /api/resumes/{slug}             Remove (asks once more on the card, no pop-up)

   CD.resumeList(edit) -> a node; `edit(saved)` opens that title in the generator (Edit, or Rebuild).
   CD.resumeList.reload() redraws it after a save. */

(() => {
  const { el, json } = CD;
  const KINDS = { frontend: "Frontend", fullstack: "Full-stack", ai: "AI" };
  let root = null;
  let edit = () => {};
  let removing = null;  // the slug asked "Remove?" once

  function link(label, href, kind, newTab) {
    const a = el("a", `btn ${kind}`, label);
    a.href = href;
    if (newTab) { a.target = "_blank"; a.rel = "noopener"; }
    return a;
  }

  function button(label, kind, act) {
    const b = el("button", `btn ${kind}`, label);
    b.type = "button";
    b.addEventListener("click", act);
    return b;
  }

  function card(s) {
    const box = el("article", `card resume-card${s.stale ? " stale" : ""}`);
    const head = el("div", "resume-card-head");
    head.append(el("h3", "", s.title), el("span", "chip", KINDS[s.track] || s.track));
    const meta = el("div", "resume-card-meta");
    meta.append(el("p", "muted", `Built ${s.made} · ${s.pages === 1 ? "1 page" : `${s.pages} pages`}`));
    if (removing === s.slug) {
      meta.append(button("Yes, remove", "text danger-text", async () => {
        await fetch(`/api/resumes/${s.slug}`, { method: "DELETE" });
        removing = null;
        reload();
      }), button("Keep", "text", () => { removing = null; reload(); }));
    } else {
      meta.append(button("Remove", "text", () => { removing = s.slug; reload(); }));
    }
    box.append(head, meta);
    if (s.stale) box.append(el("p", "notice", "Your profile has new facts since this was built."));
    const actions = el("div", "actions");
    actions.append(link("Preview", `/api/resumes/${s.slug}/pdf`, "quiet", true),
      link("Download", `/api/resumes/${s.slug}/pdf?download=true`, "ghost", false),
      button(s.stale ? "Rebuild" : "Edit", s.stale ? "" : "quiet", () => edit(s)));
    box.append(actions);
    return box;
  }

  async function reload() {
    if (!root) return;
    let found = [];
    try { found = await json("/api/resumes"); } catch { found = []; }
    root.replaceChildren(found.length
      ? el("div", "resume-grid")
      : el("p", "card muted empty", "No resumes yet. Pick a title below to build your first one."));
    if (found.length) root.firstChild.append(...found.map(card));
    CD.resumeList.count = found.length;
  }

  CD.resumeList = (onEdit) => {
    edit = onEdit;
    root = root || el("div", "resume-list");
    reload();
    return root;
  };
  CD.resumeList.reload = reload;
  CD.resumeList.count = 0;
})();
