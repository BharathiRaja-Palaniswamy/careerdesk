/* "Reach out first" (docs/PLAN.md D41): the top of a Ready job's popup. Your connections at the company (most
   useful first), a referral draft for the one you pick (CD.draftReferral: Claude's, checked, or the template),
   Copy message, and Copy resume path: the <Company> - <Role>/<Your_Name>_Resume.pdf saved at Ready, to attach.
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

  CD.reachOut = (entry) => {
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
      row.append(el("strong", "", person.name), el("span", "muted", person.position), draft);
      list.append(row);
    });
    box.append(list, holder);
    const path = resumePath(entry);
    if (path) box.append(el("p", "muted small", "The resume to attach (in the file picker, press Cmd+Shift+G and paste):"), path);
    return box;
  };
})();
