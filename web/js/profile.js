/* Profile screen, in two tabs:
     About me   everything in your profile as cards (profile-cards.js): the pool every resume is built from
     Resumes    your saved resumes (resume-list.js), then the generator to make or edit one (resume-builder.js)
   While you look at an older saved version of your profile, its resume shows instead, per track.

   GET /api/profile/facts              what you know, achieved and did at each job
   GET /api/profile/versions/{track}   the resume ordered for that track
   GET /api/profile/history/{n}/{track} an older version's resume, while you look at it

   CD.profile.refresh() redraws it after a change; CD.profile.view(n) shows version n
   (null: the current one). The chat (resume-chat.js) and versions (history.js) use these. */

(() => {
  const { el, json } = CD;
  const body = document.getElementById("profile-body");
  const NAMES = { frontend: "Frontend", fullstack: "Full-stack", ai: "AI product" };
  let track = "ai";
  let viewing = null;  // an older version's number, while you look at it
  let page = "about";  // the tab: "about" or "resumes"

  /** About me · Resumes: the two halves of the page, as tabs. */
  function pageTabs() {
    const bar = el("div", "tab-bar page-tabs");
    bar.setAttribute("role", "tablist");
    [["about", "About me"], ["resumes", "Resumes"]].forEach(([key, name]) => {
      const tab = el("button", "tab", name);
      tab.type = "button";
      tab.setAttribute("role", "tab");
      tab.setAttribute("aria-selected", String(page === key));
      tab.addEventListener("click", () => { page = key; render(); });
      bar.append(tab);
    });
    return bar;
  }

  function resumes() {
    const head = (title, text) => { const h = el("div", "section-head"); h.append(el("h2", "", title), el("p", "muted", text)); return h; };
    return [head("Your resumes", "One per title, built from About me. Preview or download any time."),
      CD.resumeList((s) => CD.resumeBuilder.open(s.title, s.track)),
      head("Make a resume", "Pick a title: the points that fit it are ticked. Untick, reorder, save."),
      CD.resumeBuilder()];
  }

  function tabs() {
    const row = el("div", "tabs");
    Object.entries(NAMES).forEach(([key, name]) => {
      const tab = el("button", `tab${key === track ? " now" : ""}`, `${name} resume`);
      tab.type = "button";
      tab.addEventListener("click", () => { track = key; render(); });
      row.append(tab);
    });
    return row;
  }

  /** The resume as it will be printed. Lines for this track are slightly bolder, to show what moved up. */
  function resume(v) {
    const doc = el("article", "card resume");
    doc.append(el("h2", "", v.name), el("p", "muted", v.contact.join(" · ")));
    doc.append(el("h3", "", "Summary"), el("p", "", v.summary));
    doc.append(el("h3", "", "Skills"), el("p", "skills", v.skills.join(" · ")));
    doc.append(el("h3", "", "Experience"));
    v.jobs.forEach((job) => {
      const role = el("p", "role");
      role.append(el("span", "", `${job.title}, ${job.company}`), el("span", "muted", `${job.start} – ${job.end || "now"}`));
      const list = el("ul");
      job.bullets.forEach((b) => list.append(el("li", b.tracks.includes(v.track) ? "lead" : "", b.text)));
      doc.append(role, list);
    });
    if (v.projects.length) {
      doc.append(el("h3", "", "Projects"));
      v.projects.forEach((p) => {
        const list = el("ul");
        p.bullets.forEach((b) => list.append(el("li", "", b.text)));
        doc.append(el("p", "role", p.name), list);
      });
    }
    doc.append(el("h3", "", "Education"));
    v.education.forEach((e) => doc.append(el("p", "", `${e.degree}, ${e.school}, ${e.finished.slice(0, 4)}`)));
    return doc;
  }

  /** The bar shown while you look at an older version: go back, or make it current. */
  function viewingBar() {
    const bar = el("div", "viewing-bar");
    const back = el("button", "btn quiet", "Back to current");
    const restore = el("button", "btn", "Restore this version");
    [back, restore].forEach((b) => { b.type = "button"; });
    back.addEventListener("click", () => view(null));
    restore.addEventListener("click", async () => {
      await fetch(`/api/profile/history/${viewing}/restore`, { method: "POST" });
      view(null);
    });
    const buttons = el("div", "actions");
    buttons.append(back, restore);
    bar.append(el("span", "", `Looking at version ${viewing}`), buttons);
    return bar;
  }

  async function render() {
    try {
      const resumeUrl = viewing ? `/api/profile/history/${viewing}/${track}` : `/api/profile/versions/${track}`;
      if (viewing) {
        body.replaceChildren(viewingBar(), tabs(), resume(await json(resumeUrl)));
      } else {
        const shown = page === "about" ? CD.profileCards(await json("/api/profile/facts")) : resumes();
        body.replaceChildren(pageTabs(), ...shown);
      }
      CD.profile.onRender(viewing);
    } catch (failed) {
      body.replaceChildren(el("p", "muted", failed.message));
    }
  }

  function view(number) {
    viewing = number;
    render();
  }

  CD.profile = { refresh: render, view, onRender: () => {} };
  render();
})();
