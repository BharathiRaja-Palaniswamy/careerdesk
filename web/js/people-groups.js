/* The people section of a job's popup: your LinkedIn connections at the company, grouped by role.

   Groups come from the server, most useful first (careerdesk/review/connections.py):
   Recruiting, Engineering managers, Engineers in your track, Other engineers, Everyone else.
   A name opens their LinkedIn profile in a new tab: you open it, CareerDesk never does.
   "Draft message" drafts a referral request right in the card (POST /api/referral/draft),
   for you to copy and send on LinkedIn yourself. Knowing no one there, "Find people to reach"
   opens ReachPeople: who to look for, and LinkedIn searches you open yourself. */

(() => {
  const { el } = CD;
  const SHOWN = 8;  // people shown per group before "Show all"
  const RELATIONS = { connection: "LinkedIn connection", worked: "Worked together", studied: "Studied together",
                      met: "Met at an event", friend: "Friend" };

  /** A referral draft for `person`, in `holder` (POST /api/referral/draft: Claude's, checked, or the template).
      `options.profileLink`: also offer their LinkedIn profile link (the People tab; "Reach out first" doesn't). */
  function draftFor(job, person, holder, options = { profileLink: true }) {
    const box = el("div", "drafter");
    const relation = el("select", "reason");
    Object.entries(RELATIONS).forEach(([key, label]) => {
      const option = el("option", "", label);
      option.value = key;
      relation.append(option);
    });
    relation.setAttribute("aria-label", `How you know ${person.name}`);
    const where = el("input");
    where.placeholder = "Where (optional), e.g. Northwind";
    where.maxLength = 80;
    const go = el("button", "btn ghost", "Draft");
    go.type = "button";
    const out = el("div", "draft");
    go.addEventListener("click", async () => {
      go.disabled = true;
      const response = await fetch("/api/referral/draft", { method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ track: job.track, role: job.role, company: job.company, name: person.name,
                               job_id: job.job_id || "",
                               relation: relation.value, where: relation.value === "connection" || relation.value === "friend" ? "" : where.value.trim() }) });
      go.disabled = false;
      if (!response.ok) { out.replaceChildren(el("p", "warn", "Couldn't draft it. Try again.")); return; }
      const made = await response.json();
      const text = el("textarea");
      text.rows = 9;
      text.value = made.message;
      const count = el("span", "muted", `${made.message.length} characters`);
      text.addEventListener("input", () => { count.textContent = `${text.value.length} characters`; });
      const copy = el("button", "btn ghost", "Copy");
      copy.type = "button";
      copy.addEventListener("click", async () => {
        try { await navigator.clipboard.writeText(text.value); copy.textContent = "Copied"; } catch { copy.textContent = "Select and copy"; }
      });
      const row = el("div", "actions");
      row.append(copy, count);
      if (options.profileLink && person.url) row.append(profileLink(person, "Open their LinkedIn to send"));
      out.replaceChildren(text, row);
    });
    const controls = el("div", "drafter-controls");
    controls.append(relation, where, go);
    box.append(controls, out);
    holder.replaceChildren(box);
  }

  CD.draftReferral = draftFor;

  function profileLink(person, label) {
    return CD.outLink(label || person.name, person.url);
  }

  function personRow(job, person) {
    const row = el("li", "person-row");
    const who = el("div", "person-line");
    who.append(person.url ? profileLink(person) : el("strong", "", person.name), el("span", "muted", person.position));
    const holder = el("div");
    const draft = el("button", "btn quiet small", "Draft message");
    draft.type = "button";
    draft.addEventListener("click", () => draftFor(job, person, holder));
    who.append(draft);
    row.append(who, holder);
    return row;
  }

  function group(job, { group: name, people }, open) {
    const box = el("details", "people-group");
    box.open = open;
    box.append(el("summary", "", `${name} · ${people.length}`));
    const list = el("ul", "people-list");
    people.slice(0, SHOWN).forEach((p) => list.append(personRow(job, p)));
    box.append(list);
    if (people.length > SHOWN) {
      const more = el("button", "btn quiet small", `Show all ${people.length}`);
      more.type = "button";
      more.addEventListener("click", () => { people.slice(SHOWN).forEach((p) => list.append(personRow(job, p))); more.remove(); });
      box.append(more);
    }
    return box;
  }

  /** The section for a job's popup. When you know no one there, a way to find people (ReachPeople). */
  CD.peopleSection = (entry) => {
    if (!entry.known) {
      const none = el("div", "people-section");
      const find = el("button", "btn quiet small", "Find people to reach");
      find.type = "button";
      const job = entry.job;
      find.addEventListener("click", () => CD.reach({ id: job.job_id, role: job.role, company: job.company, track: job.track }));
      none.append(el("p", "muted", `You don't know anyone at ${job.company} yet.`), find);
      return [none];
    }
    const section = el("div", "people-section");
    section.append(el("p", "label", `You know ${entry.known} ${entry.known > 1 ? "people" : "person"} at ${entry.job.company}`));
    entry.connections.forEach((g, i) => section.append(group(entry.job, g, i < 2)));  // the two most useful groups open
    return [section];
  };
})();
