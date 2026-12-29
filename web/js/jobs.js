/* Jobs screen (real data): a short list of jobs you'd likely want, not every job found.

   GET  /api/jobs           the cards, checked and scored by the server (careerdesk/jobs/listing.py)
   POST /api/jobs/refresh   read every company's job board again

   What keeps the list short:
     one card per job      the same role posted several times is merged ("Seen on", every place)
     similar roles folded  one card per company and track; the rest are counted on it ("+N similar")
     a fit floor           jobs under MIN_FIT are hidden
     a daily cap           the best DAILY_CAP show; "Show more" for the rest
     not interested        "Not interested" hides a job, for good (saved on the server)
     already acted on      jobs you're interested in or applied to leave this list: they live in Applications
   Hidden jobs are in the Hidden tab with the reason. Jobs hidden only for being older than
   a week are counted there, not listed: they are just stale.
   Order: your StarPlace companies first (★), then New jobs (first found in the last 2 days),
   then rank: 70% the job's fit, 30% the company's weight. Each card is drawn by jobcard.js. */

(() => {
  const { el, state, json } = CD;
  const list = document.getElementById("job-list");
  const filters = document.getElementById("job-filters");
  const status = document.getElementById("refresh-status");
  const refreshButton = document.getElementById("refresh");
  const MIN_FIT = 60;
  const DAILY_CAP = 10;
  const TABS = { all: "All", frontend: "Frontend", fullstack: "Full-stack", ai: "AI product", hidden: "Hidden" };
  const STALE = "Posted more than";
  let showing = "all";
  let more = false;
  let refreshed = null;
  let h1bFile = "";

  /** Why a job is hidden, or "" when it is shown. */
  CD.hidden = (job) => {
    if (job.skip_reason) return job.skip_reason;
    if (job.dismissed) return "You: not interested";
    if (job.score < MIN_FIT) return `Fit ${job.score}: under ${MIN_FIT}`;
    if (job.folded) return "Folded under a better role at the same company";
    return "";
  };

  function describe(report) {
    if (!report) return "Not read yet. Press Refresh to read the companies' job boards.";
    const failed = report.failed.length ? ` Couldn't read: ${report.failed.join(", ")}.` : "";
    const adzuna = report.adzuna === null || report.adzuna === undefined ? " Adzuna: off (no key)."
      : ` Adzuna: ${report.adzuna} roles of your kind.`;
    const remotive = report.remotive === null ? " Remotive: today's 4 fetches used."
      : report.remotive === undefined ? "" : ` Remotive: ${report.remotive} remote roles of your kind.`;
    const requests = report.requests ? ` ${report.requests} requests, all to free sources.` : "";
    const found = report.discovered ? ` ${report.discovered} new companies discovered.` : "";
    return `Read ${report.at}: ${report.companies} companies, ${report.read.toLocaleString()} postings, `
      + `${report.kept.toLocaleString()} your kind of role.${remotive}${adzuna}${found}${requests}${failed}`;
  }

  CD.loadJobs = async () => {
    try {
      const found = await json("/api/jobs");
      state.jobs = found.jobs;
      refreshed = found.refresh;
      h1bFile = found.h1b_file;
    } catch (failed) {
      refreshed = null;
      status.textContent = failed.message;
    }
    CD.changed();
  };

  refreshButton.addEventListener("click", async () => {
    refreshButton.disabled = true;
    status.textContent = "Reading every company's job board… (about 10 seconds)";
    try {
      const response = await fetch("/api/jobs/refresh", { method: "POST" });
      if (!response.ok) {
        const said = await response.json().catch(() => ({}));
        throw new Error(said.detail || "The refresh didn't finish. Try again.");
      }
      await CD.loadJobs();
    } catch (failed) {
      status.textContent = failed.message;
    } finally {
      refreshButton.disabled = false;
    }
  });

  function ordered(jobs) {
    return [...jobs].sort((a, b) => (CD.starred(b.company) - CD.starred(a.company)) || (b.new - a.new) || b.rank - a.rank);
  }

  function capped(cards, total) {
    if (total > cards.length) {
      const rest = el("button", "btn ghost show-more", `Show ${total - cards.length} more`);
      rest.type = "button";
      rest.addEventListener("click", () => { more = true; CD.changed(); });
      cards.push(rest);
    }
    return cards;
  }

  function hiddenTab() {
    const hidden = state.jobs.filter((j) => CD.hidden(j) && !j.folded);
    const stale = hidden.filter((j) => j.skip_reason.startsWith(STALE));
    const listed = hidden.filter((j) => !j.skip_reason.startsWith(STALE));
    const today = more ? listed : listed.slice(0, DAILY_CAP * 3);
    const note = el("p", "muted", `${stale.length} more are only older than two weeks, so they aren't listed.`);
    return [note, ...capped(today.map(CD.jobCard), listed.length)];
  }

  /** Why the list is empty: usually that the last refresh is old, so every role in it is past two weeks. */
  function emptyNote() {
    if (!refreshed) return "No jobs yet. Press Refresh to read the companies' job boards.";
    const days = Math.floor((Date.now() - new Date(String(refreshed.at).replace(" ", "T"))) / 86400000);
    return days >= 2 ? `Nothing new since the last refresh (${CD.shortDate(refreshed.at)}, ${days} days ago). Press Refresh to read today's roles.`
      : "No jobs here today.";
  }

  /** One short line (when, how many of your kind), and everything else folded under Details. */
  function statusLine() {
    if (!refreshed) return [el("span", "", describe(refreshed))];
    const more = el("details", "status-details");
    more.append(el("summary", "", "Details"), el("p", "", describe(refreshed) + (h1bFile ? ` H-1B data: ${h1bFile}.`
      : " H-1B data: not imported yet (see docs/PLAN.md, H-1B data).")));
    const failed = refreshed.failed.length ? ` · ${refreshed.failed.length} source${refreshed.failed.length > 1 ? "s" : ""} couldn't be read` : "";
    return [el("span", "", `Last refresh ${CD.shortDate(refreshed.at)} · ${refreshed.kept.toLocaleString()} roles of your kind${failed}`), more];
  }

  CD.draw.jobs = () => {
    status.replaceChildren(...statusLine());
    filters.replaceChildren(...Object.entries(TABS).map(([key, name]) => {
      const tab = el("button", `tab${key === showing ? " now" : ""}`, name);
      tab.type = "button";
      tab.addEventListener("click", () => { showing = key; more = false; CD.changed(); });
      return tab;
    }));

    if (showing === "hidden") {
      list.replaceChildren(...hiddenTab());
      return;
    }
    const open = (j) => !CD.inReview(j.id) && !CD.applied(j.id);  // already acted on: in Applications
    const shown = ordered(state.jobs.filter((j) => open(j) && !CD.hidden(j) && (showing === "all" || j.track === showing)));
    const today = more ? shown : shown.slice(0, DAILY_CAP);
    const cards = capped(today.map(CD.jobCard), shown.length);
    list.replaceChildren(...(cards.length ? cards : [el("p", "card muted", emptyNote())]));
  };
})();
