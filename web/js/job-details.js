/* A job's details: what the popup on the Applications board shows (job-popup.js).

   CD.jobDetails(item) -> nodes, for a board item {column, job, entry?, app?}:
     Up next           Proceed / Ignore
     Getting ready     the review agent's step, or why it needs your attention (Try again)
     Approve resume    what Claude changed and added, Approve / Regenerate (resume-approval.js, D40)
     Waiting on conn.  Reach out first: drafts, I sent it, Apply now (reach-out.js, D45)
     Ready to apply    who you reached out to, whether the resume fit as is, then Application · Resume ·
                       People · Interview (review-tabs.js), and Apply / Not now
     Applying          what Apply filled and left, the resume sent, and "I submitted it"
     Applied and on    the dates, the resume sent, and the next step (interview, offer) or Close
   Apply (POST /api/apply) opens the form in a window you can see and fills it; you press Submit there. */

(() => {
  const { el } = CD;
  const working = {};  // job id -> what Apply did, while you finish the form (the popup reads it too)
  CD.working = working;

  function button(label, kind, act) {
    const b = el("button", kind, label);
    b.type = "button";
    b.addEventListener("click", () => act(b));
    return b;
  }

  async function send(url, method, body) {
    const response = await fetch(url, { method, headers: { "Content-Type": "application/json" }, body: body && JSON.stringify(body) });
    const data = await response.json();
    if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "That didn't work. Try again.");
    return data;
  }

  function section(title, lines, kind) {
    const box = el("div", "ready-part");
    box.append(el("p", "label", title));
    const ul = el("ul", "why");
    lines.forEach((line) => ul.append(el("li", kind || "", line)));
    box.append(ul);
    return box;
  }

  /** An application to a new status: from the popup's buttons, a card's button, or a drag on the board.
      Once submitted ("applied"), the job leaves the review queue. */
  CD.moveApplication = async (app, status) => {
    await send(`/api/apply/${app.id}/status`, "POST", { status });
    if (status === "applied") {
      delete working[app.job_id];
      await fetch(`/api/review/${encodeURIComponent(app.job_id)}`, { method: "DELETE" });
      await CD.loadReview();
    }
    await CD.loadApplications();
  };

  /** After Apply, or for an application you started earlier: what was filled, what's left, "I submitted it". */
  function progress(app, done) {
    const box = el("div", "apply-result");
    if (done && done.error) box.append(el("p", "warn", done.error));
    box.append(el("p", "", done ? (done.opened
      ? "Opened in a browser window and filled in. Check the page, finish what's left, and press Submit there."
      : app.note) : `You started this application ${CD.shortDate(app.started)}. Finish it on the company's page, then:`));
    if (app.filled.length) box.append(el("p", "muted", `Filled: ${app.filled.join(" · ")}`));
    if (app.left.length) box.append(section("Left for you", app.left, "gap"));
    const actions = el("div", "actions");
    actions.append(button("I submitted it", "btn", (b) => { b.disabled = true; CD.moveApplication(app, "applied"); }),
      CD.outLink("Resume sent", `/api/apply/${app.id}/resume`));
    box.append(actions);
    return box;
  }

  async function apply(entry, b) {
    b.disabled = true;
    b.textContent = "Opening the application…";
    const job = entry.job;
    try {
      working[job.job_id] = await send("/api/apply", "POST", { job_id: job.job_id, company: job.company, role: job.role,
        track: job.track, url: job.url, description: job.description });
    } catch (failed) {
      working[job.job_id] = { error: failed.message, opened: false, application: { id: "", filled: [], left: [], note: "" } };
    }
    await CD.loadApplications();
    CD.changed();
  }

  /** A job still in the review queue: getting ready, needing attention, ready to apply, or closed. */
  function reviewDetails(entry) {
    const id = entry.job.job_id;
    const nodes = [];
    if (working[id] && working[id].application.id) return [progress(working[id].application, working[id])];
    if (working[id]) nodes.push(el("p", "warn", working[id].error));
    if (entry.status === "upnext") return [el("p", "muted", "Up next: Proceed to have the review agent prepare it."), CD.window.buttons(entry)];
    if (entry.status === "approve") return CD.resumeApproval(entry);
    if (entry.status === "waiting") return [CD.reachOut(entry)];  // Waiting on connection (reach-out.js, D45)
    if (entry.status === "queued" || entry.status === "preparing") {
      return [el("p", "muted", entry.status === "preparing" ? `${entry.step}…` : "Waiting for the review agent…")];
    }
    if (entry.status === "attention") nodes.push(el("p", "warn", entry.problem));
    if (entry.status === "ready" && entry.reached_to) nodes.push(el("p", "muted small", `You reached out to ${entry.reached_to}.`));
    if (entry.status === "ready" && entry.fits) nodes.push(el("p", "approve-why", `Your resume fits as it is: ${entry.fit_reason}`));
    if (entry.status === "ready" && entry.base_note) nodes.push(el("p", "muted small", entry.base_note));
    const actions = el("div", "actions");
    if (entry.status === "ready") actions.append(button("Apply", "btn", (b) => apply(entry, b)));
    const decide = CD.window.buttons(entry);  // Try again / Ignore, or Not now
    if (decide) actions.append(...decide.children);
    if (entry.status === "closed") {
      actions.append(button("Remove", "btn quiet", async () => {
        await send(`/api/review/${encodeURIComponent(id)}`, "DELETE");
        CD.loadReview();
      }));
    }
    if (entry.status === "ready") nodes.push(...CD.reviewTabs(entry, actions));  // Application · Resume · People · Interview
    else nodes.push(actions);
    return nodes;
  }

  const NEXT = { applied: [["interview", "Got an interview"]], interview: [["offer", "Got an offer"]], offer: [] };

  /** An application you submitted: when, the resume sent, what was left, and its next step. */
  function applicationDetails(app) {
    const nodes = [el("p", "muted", [`Started ${CD.shortDate(app.started)}`, app.applied ? `applied ${CD.shortDate(app.applied)}` : ""]
      .filter(Boolean).join(" · "))];
    if (app.changes.length) nodes.push(section("How the resume was tailored", app.changes));
    if (app.left.length) nodes.push(section("Left for you on the form", app.left, "gap"));
    const actions = el("div", "actions");
    (NEXT[app.status] || []).forEach(([status, label]) => actions.append(button(label, "btn", () => CD.moveApplication(app, status))));
    if (app.status !== "closed") actions.append(button("Close", "btn quiet", () => CD.moveApplication(app, "closed")));
    else actions.append(button("Reopen", "btn quiet", () => CD.moveApplication(app, "applied")));
    if (app.resume) actions.append(CD.outLink("Resume sent", `/api/apply/${app.id}/resume`));
    nodes.push(actions);
    return nodes;
  }

  CD.jobDetails = (item) => {
    const nodes = item.job.url ? [CD.outLink("Open posting", item.job.url)] : [];
    if (item.app && item.app.status === "filling") {
      const done = working[item.job.job_id];
      return [...nodes, progress(item.app, done && done.application.id ? done : null)];
    }
    if (item.app) return [...nodes, ...applicationDetails(item.app)];
    return [...nodes, ...reviewDetails(item.entry)];
  };
})();
