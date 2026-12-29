/* Loading the jobs you're working on: the review queue and your applications, the two halves of the
   Applications board (board.js).

   CD.loadReview()        GET /api/review: jobs the review agent prepares; reread every few seconds while it works
   CD.loadApplications()  GET /api/applications: every application, each with jobId (so Jobs can mark it) and
                          thisWeek (submitted in the last 7 days: the weekly count in the sidebar) */

(() => {
  const { state, json } = CD;
  let polling = null;

  CD.loadReview = async () => {
    try {
      state.review = await json("/api/review");
    } catch {
      state.review = [];
    }
    const busy = state.review.some((e) => e.status === "queued" || e.status === "preparing");
    if (busy && !polling) polling = setInterval(CD.loadReview, 3000);
    if (!busy && polling) { clearInterval(polling); polling = null; }
    CD.changed();
  };

  CD.loadApplications = async () => {
    try {
      const apps = await json("/api/applications");
      const weekAgo = Date.now() - 7 * 24 * 3600 * 1000;
      state.applications = apps.map((a) => ({ ...a, jobId: a.job_id,
        thisWeek: Boolean(a.applied) && new Date(a.applied.replace(" ", "T")).getTime() >= weekAgo }));
    } catch {
      state.applications = [];
    }
    CD.changed();
  };
})();
