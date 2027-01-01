/* Applications board: every job from Up next to an offer, as cards in columns (like Jira).

   One card per job. The board fills itself, at most 10 jobs at a time from Up next to Applying (the window: D39,
   careerdesk/review/window.py; its buttons are in window-actions.js). A job in the review queue (state.review)
   sits in the agent's columns until you apply; once it has an application (state.applications), that is its card:
     Up next         picked for you from Jobs: Proceed (the agent starts) or Ignore (Not interested)
     Getting ready   the review agent is preparing it (a red "Needs attention" when it couldn't finish)
     Approve resume  Claude customized the resume: review what changed and was added, Approve or Regenerate
     Waiting on connection  you have connections there: reach out, press I sent it, Ready 24 hours later (D45)
     Ready to apply  resume tailored, form read, people found (or Not now)
     Applying        the form was opened; waiting for you to press Submit there
     Applied · Interview · Offer   as things happen
   Closed jobs (posting gone, or you closed the application) are hidden; "Show closed" adds their column.
   In each column, Discord requests and StarPlace companies come first (rule D33), then the order you added them.
   A card's button is its next step; clicking the card opens its details in a popup (job-popup.js).
   An application's card can also be dragged between Applying, Applied, Interview, Offer and Closed. The first two
   columns are the review agent's: a job gets there when it is prepared, so nothing is dropped into them. */

(() => {
  const { el, state } = CD;
  const root = document.getElementById("kanban");
  const COLUMNS = [
    ["upnext", "Up next"], ["getting", "Getting ready"], ["approve", "Approve resume"], ["waiting", "Waiting on connection"],
    ["ready", "Ready to apply"], ["filling", "Applying"],
    ["applied", "Applied"], ["interview", "Interview"], ["offer", "Offer"], ["closed", "Closed"],
  ];
  const NEXT = { filling: ["applied", "I submitted it"], applied: ["interview", "Got an interview"],
                 interview: ["offer", "Got an offer"] };
  const MOVABLE = new Set(["filling", "applied", "interview", "offer", "closed"]);  // columns you move cards between
  let showClosed = false;
  let dragged = null;  // the application being dragged

  /** Every job as one item: {column, job, entry?, app?, when}. An application wins over its review queue entry. */
  function items() {
    const apps = new Map();
    state.applications.forEach((a) => {  // the latest application for each job
      const seen = apps.get(a.jobId);
      if (!seen || a.started > seen.started) apps.set(a.jobId, a);
    });
    const fromReview = state.review.filter((e) => !apps.has(e.job.job_id)).map((e) => ({
      column: { upnext: "upnext", approve: "approve", waiting: "waiting", ready: "ready", closed: "closed" }[e.status] || "getting",
      job: e.job, entry: e, when: e.added }));
    const fromApps = [...apps.values()].map((a) => {
      const entry = state.review.find((e) => e.job.job_id === a.jobId);
      return { column: a.status, job: entry ? entry.job : { job_id: a.jobId, company: a.company, role: a.role, source: "" },
               entry, app: a, when: a.started };
    });
    return [...fromReview, ...fromApps];
  }

  function meta(item) {
    if (item.app) return item.app.applied ? `Applied ${CD.shortDate(item.app.applied)}` : `Started ${CD.shortDate(item.app.started)}`;
    const e = item.entry;
    if (e.status === "preparing") return `${e.step}…`;
    if (e.status === "queued") return "Waiting for the review agent";
    if (e.status === "approve") return `${e.new_lines.length + e.new_skills.length} new points, ${e.reworded.length} reworded: open to review`;
    if (e.status === "waiting") return CD.reachStatus(e) || "Reach out, then press I sent it";
    if (e.status === "ready" && e.fits) return "Resume fits as it is";
    if (e.status === "upnext") return [CD.places(e.job.location), e.job.score ? `fit ${e.job.score}` : ""].filter(Boolean).join(" · ");
    return [CD.places(e.job.location), e.job.score ? `fit ${e.job.score}` : ""].filter(Boolean).join(" · ");
  }

  function card(item) {
    const box = el("article", `card kanban-card${item.entry && item.entry.status === "attention" ? " attention" : ""}`);
    box.tabIndex = 0;
    box.setAttribute("role", "button");
    box.setAttribute("aria-label", `${item.job.role} at ${item.job.company}: details`);
    box.append(el("p", "kanban-company", item.job.company), el("p", "kanban-role", item.job.role), el("p", "kanban-meta", meta(item)));
    const tags = el("div", "chips");
    if (item.job.source === "discord") tags.append(el("span", "chip source", "Discord"));
    if (CD.starred(item.job.company)) tags.append(el("span", "chip source", "★ StarPlace"));
    if (item.entry && item.entry.status === "attention") tags.append(el("span", "chip status attention", "Needs attention"));
    if (tags.children.length) box.append(tags);
    const decide = !item.app && CD.window.buttons(item.entry);
    if (decide) box.append(decide);
    const next = item.app && NEXT[item.app.status];
    if (next) {
      const b = el("button", "btn ghost small", next[1]);
      b.type = "button";
      b.addEventListener("click", (event) => { event.stopPropagation(); CD.moveApplication(item.app, next[0]); });
      box.append(b);
    }
    if (item.app) {
      box.draggable = true;
      box.addEventListener("dragstart", (event) => { dragged = item.app; event.dataTransfer.effectAllowed = "move"; box.classList.add("dragging"); });
      box.addEventListener("dragend", () => { dragged = null; box.classList.remove("dragging"); });
    }
    const open = () => CD.openJob(item);
    box.addEventListener("click", open);
    box.addEventListener("keydown", (event) => { if (event.key === "Enter" || event.key === " ") { event.preventDefault(); open(); } });
    return box;
  }

  /** A column you can drop an application's card into: it moves to that status. */
  function dropTarget(box, status) {
    box.addEventListener("dragover", (event) => {
      if (!dragged) return;
      event.preventDefault();
      box.classList.add("drop-here");
    });
    box.addEventListener("dragleave", (event) => { if (!box.contains(event.relatedTarget)) box.classList.remove("drop-here"); });
    box.addEventListener("drop", (event) => {
      event.preventDefault();
      box.classList.remove("drop-here");
      if (dragged && dragged.status !== status) CD.moveApplication(dragged, status);
    });
  }

  function column([key, name], all) {
    const here = all.filter((i) => i.column === key).sort((a, b) => a.when.localeCompare(b.when));
    const ordered = [...here.filter((i) => CD.firstUp(i.job)), ...here.filter((i) => !CD.firstUp(i.job))];
    const box = el("section", "kanban-column");
    const head = el("header", "kanban-head");
    head.append(el("h2", "", name), el("span", "kanban-count", String(ordered.length)));
    box.append(head, ...(ordered.length ? ordered.map(card) : [el("p", "kanban-empty", "Nothing here")]));
    if (MOVABLE.has(key)) dropTarget(box, key);
    return box;
  }

  CD.boardItems = items;

  CD.draw.board = () => {
    if (!root) return;
    const all = items();
    const closed = all.filter((i) => i.column === "closed").length;
    const toggle = el("button", "btn quiet small", showClosed ? "Hide closed" : `Show closed (${closed})`);
    toggle.type = "button";
    toggle.addEventListener("click", () => { showClosed = !showClosed; CD.draw.board(); });
    const bar = el("div", "kanban-bar");
    bar.append(el("p", "muted", `${all.length - closed} jobs in progress`), toggle);
    const lanes = el("div", "kanban");
    lanes.append(...COLUMNS.filter(([key]) => showClosed || key !== "closed").map((c) => column(c, all)));
    root.replaceChildren(bar, lanes);
  };
})();
