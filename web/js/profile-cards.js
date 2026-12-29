/* Profile cards: everything in your profile, as cards (GET /api/profile/facts).

     About         who you are, years in roles, contact
     What I know   your skills, grouped: Core (every track you want), then by track
     Achievements  every line with a measurable result, and where it happened
     Experience    one card per job: title, company, dates, how long, and everything you did there
     Projects & demos   each app you built and its demo link (shown even when empty: it grows as you build)
     Education
   Read only: changes go through "Change your profile" on the right. */

(() => {
  const { el } = CD;

  function card(title, ...parts) {
    const box = el("section", "card fact-card");
    box.append(el("h3", "fact-title", title), ...parts);
    return box;
  }

  function list(lines) {
    const ul = el("ul", "fact-lines");
    lines.forEach((line) => ul.append(el("li", "", line)));
    return ul;
  }

  function about(f) {
    const head = el("div", "who");
    const left = el("div");
    left.append(el("h2", "", f.name), el("p", "muted", f.headline),
      el("p", "muted", [f.location, f.email, f.phone].filter(Boolean).join(" · ")));
    const right = el("div");
    right.append(el("p", "stat", `${f.years} yrs`), el("p", "label", "in roles"));
    head.append(left, right);
    return card("About", head);
  }

  function skills(f) {
    const groups = Object.entries(f.skills).map(([name, names]) => {
      const row = el("div", "skill-group");
      const chips = el("div", "chips");
      names.forEach((n) => chips.append(el("span", "chip", n)));
      row.append(el("p", "label", name), chips);
      return row;
    });
    return card("What I know", ...groups);
  }

  function achievements(f) {
    const ul = el("ul", "fact-lines");
    f.achievements.forEach((a) => {
      const li = el("li", "", a.text);
      li.append(el("span", "where", ` · ${a.where}`));
      ul.append(li);
    });
    return card(`Achievements (${f.achievements.length})`, ul);
  }

  function job(j) {
    const head = el("div", "job-head");
    const left = el("div");
    left.append(el("p", "title", `${j.title} · ${j.company}`), el("p", "muted", [j.location, j.about].filter(Boolean).join(" · ")));
    head.append(left, el("p", "muted dates", `${j.dates} · ${j.length}`));
    return card("", head, list(j.lines.map((b) => b.text)));
  }

  function experience(f) {
    const box = el("div", "fact-group");
    box.append(el("h3", "group-title", "Experience"), ...f.jobs.map(job));
    return box;
  }

  /** Your projects and their demo links: what referral notes and resumes can point to. Grows as you build. */
  function projects(f) {
    if (!f.projects.length) {
      return card("Projects & demos", el("p", "muted", "None yet. Add each app you build, with its demo link, " +
        "and resumes and referral notes can point to it."));
    }
    return card("Projects & demos", ...f.projects.map((p) => {
      const part = el("div", "project");
      const head = el("p", "title", p.name);
      if (p.link) head.append(" ", CD.outLink(/github\.com/.test(p.link) ? "Code" : "Demo", p.link));  // .out-link adds the ↗
      part.append(head, el("p", "muted", p.about), list(p.bullets.map((b) => b.text)));
      return part;
    }));
  }

  function education(f) {
    return card("Education", list(f.education.map((e) => `${e.degree}, ${e.school} (${e.finished.slice(0, 4)})`)));
  }

  CD.profileCards = (f) => [about(f), skills(f), achievements(f), experience(f), projects(f), education(f)];
})();
