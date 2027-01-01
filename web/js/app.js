/* The app shell: switching screens, the shared state, and small helpers.

   CD.state holds what the screens share, while the page is open:
     jobs          found jobs, real: GET /api/jobs (jobs.js reloads them after a refresh)
     review        the review queue, real: GET /api/review (pipeline.js loads it, and rereads it
                   every few seconds while the review agent is working)
     applications  your applications, real: GET /api/applications (pipeline.js loads them)
     stars         StarPlace companies (mock: web/mock/companies.json, plus what you add)
     contacts      people you saved in ReachPeople, by job id

   A screen draws itself in CD.draw[name](). After any change, CD.changed()
   redraws every screen and the counts, so they never disagree.
   Text is always set as text, never HTML. */

window.CD = (() => {
  const state = { jobs: [], review: [], applications: [], stars: [], contacts: {} };
  const draw = {};
  const WEEKLY_TARGET = 30;  // from your preferences, once module 2 reads them

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
  }

  /** "2026-12-21 10:42" or "2026-12-21" as "Dec 21" (with the year when it isn't this year). */
  function shortDate(value) {
    const [y, m, d] = String(value || "").slice(0, 10).split("-").map(Number);
    if (!y || !m || !d) return value || "";
    const month = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][m - 1];
    return y === new Date().getFullYear() ? `${month} ${d}` : `${month} ${d}, ${y}`;
  }

  /** A link the page may follow: an https:// address, or the app's own (/api/…). Anything else, such as a
      "javascript:" link in a job board's data, is never made clickable. */
  function safeHref(url) {
    const value = String(url || "");
    if (value.startsWith("/") && !value.startsWith("//")) return value;
    try {
      return new URL(value).protocol === "https:" ? value : "";
    } catch {
      return "";
    }
  }

  /** A link that opens in a new tab, only when safeHref allows it; otherwise just its label, as text. */
  function outLink(label, href) {
    const safe = safeHref(href);
    if (!safe) return el("span", "", label);
    const a = el("a", "out-link", label);
    a.href = safe;
    a.target = "_blank";
    a.rel = "noopener noreferrer";
    return a;
  }

  /** Rule D33: jobs you asked for in Discord, and jobs at companies you starred, come first. */
  function firstUp(job) {
    return job.source === "discord" || starred(job.company);
  }

  /** A long list of places, shortened: "San Francisco; New York City +6 more". */
  function places(location) {
    const each = [...new Set((location || "").split(/;\s*/).map((p) => p.trim()).filter(Boolean))];
    return each.length > 2 ? `${each.slice(0, 2).join("; ")} +${each.length - 2} more` : each.join("; ");
  }

  async function json(url) {
    const response = await fetch(url);
    if (!response.ok) throw new Error(`Couldn't load ${url}`);
    return response.json();
  }

  function show(name) {
    document.querySelectorAll(".screen").forEach((s) => s.classList.toggle("now", s.id === name));
    document.querySelectorAll(".nav button").forEach((b) => b.classList.toggle("now", b.dataset.screen === name));
  }

  function starred(company) {
    return state.stars.some((s) => s.name.toLowerCase() === company.toLowerCase());
  }

  function inReview(jobId) {
    return state.review.some((e) => e.job.job_id === jobId);
  }

  /** A job you asked for directly (Add a posting, a referral): straight to Getting ready, the agent starts (D39).
      Roles from Jobs go through Up next instead (window-actions.js). The job's text goes along for jobs you brought. */
  async function prepareNow(job) {
    await fetch("/api/review", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ job_id: job.id, company: job.company, role: job.role, track: job.track, url: job.url || "",
                             location: job.location || "", score: job.score || 0, description: job.description || "" }) });
    await CD.loadReview();
  }

  function applied(jobId) {
    return state.applications.some((a) => a.jobId === jobId);
  }

  function changed() {
    Object.values(draw).forEach((fn) => fn());
    const open = state.jobs.filter((j) => !CD.hidden(j) && !inReview(j.id) && !applied(j.id));
    document.getElementById("count-jobs").textContent = open.length || "";
    const ready = state.review.filter((e) => e.status === "ready" && !applied(e.job.job_id));
    document.getElementById("count-applications").textContent = ready.length || "";  // ready to apply
    document.getElementById("count-stars").textContent = state.stars.length || "";
    const done = state.applications.filter((a) => a.thisWeek).length;
    document.getElementById("week-done").textContent = done;
    document.getElementById("week-target").textContent = WEEKLY_TARGET;
    document.getElementById("week-bar").style.width = `${Math.min(100, (done / WEEKLY_TARGET) * 100)}%`;
  }

  document.querySelectorAll(".nav button").forEach((b) => b.addEventListener("click", () => show(b.dataset.screen)));

  async function start() {
    state.stars = await json("mock/companies.json");
    await Promise.all([CD.loadJobs(), CD.loadApplications(), CD.loadReview()]);
  }

  return { state, draw, el, json, shortDate, safeHref, outLink, firstUp, places, changed, applied, inReview, prepareNow, starred, start };
})();
