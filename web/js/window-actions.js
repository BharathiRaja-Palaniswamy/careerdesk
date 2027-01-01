/* The Applications window's actions (docs/PLAN.md D39), in one place; the server decides what fills the window
   (careerdesk/review/window.py).

     CD.window.proceed(jobId)    Up next -> Getting ready: the review agent starts
     CD.window.ignore(jobId)     out of the window and Not interested (Ignore, Not now)
     CD.window.nextInLine(job)   a role from Jobs into Up next now
     CD.window.buttons(entry)    the buttons for a window card: Proceed / Ignore in Up next, Try again / Ignore when
                                 it needs attention, Not now when ready to apply; null otherwise */

(() => {
  const { el } = CD;
  const id = (jobId) => encodeURIComponent(jobId);

  async function post(url, body) {
    const response = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" },
                                        body: body ? JSON.stringify(body) : undefined });
    if (!response.ok) throw new Error("That didn't work. Try again.");
    await CD.loadReview();
  }

  function button(label, kind, act) {
    const b = el("button", `btn small ${kind}`, label);
    b.type = "button";
    b.addEventListener("click", (event) => { event.stopPropagation(); b.disabled = true; act().catch(() => { b.disabled = false; }); });
    return b;
  }

  CD.window = {
    proceed: (jobId) => post(`/api/review/${id(jobId)}/proceed`),
    ignore: (jobId) => post(`/api/review/${id(jobId)}/ignore`),
    nextInLine: (job) => post("/api/review/next", { job_id: job.id, company: job.company, role: job.role, track: job.track,
                                                   url: job.url || "", location: job.location || "", score: job.score || 0 }),

    buttons(entry) {
      if (!entry) return null;
      const jobId = entry.job.job_id;
      const row = el("div", "window-actions");
      if (entry.status === "upnext") {
        row.append(button("Proceed", "", () => CD.window.proceed(jobId)), button("Ignore", "quiet", () => CD.window.ignore(jobId)));
      } else if (entry.status === "attention") {
        row.append(button("Try again", "ghost", () => post(`/api/review/${id(jobId)}/retry`)),
          button("Ignore", "quiet", () => CD.window.ignore(jobId)));
      } else if (entry.status === "ready") {
        row.append(button("Not now", "quiet", () => CD.window.ignore(jobId)));
      } else {
        return null;
      }
      return row;
    },
  };
})();
