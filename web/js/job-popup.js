/* The job popup (like Jira's issue view): click a card on the Applications board to open it.

   CD.openJob(item) shows the job's title, company, chips and column, then its details (job-details.js).
   It stays in step with the board: when the job changes (the agent finishes, you apply, a status moves),
   it redraws, but only when something changed, so a message you're drafting in it is kept.
   Esc, the × or a click outside closes it. Built on <dialog>, so focus stays inside while it's open. */

(() => {
  const { el } = CD;
  const NAMES = { getting: "Getting ready", ready: "Ready to apply", filling: "Applying", applied: "Applied",
                  interview: "Interview", offer: "Offer", closed: "Closed" };
  const dialog = el("dialog", "job-popup");
  document.body.append(dialog);
  let openId = null;
  let shown = "";  // what is drawn, so it redraws only on a change

  function head(item) {
    const box = el("header", "job-popup-head");
    const titles = el("div");
    titles.append(el("p", "kanban-company", item.job.company), el("h2", "", item.job.role));
    const tags = el("div", "chips");
    tags.append(el("span", `chip status ${item.column}`, NAMES[item.column] || item.column));
    if (item.job.score) tags.append(el("span", "chip", `fit ${item.job.score}`));
    if (item.job.location) tags.append(el("span", "chip", CD.places(item.job.location)));
    if (item.job.source === "discord") tags.append(el("span", "chip source", "From Discord request"));
    if (CD.starred(item.job.company)) tags.append(el("span", "chip source", "★ StarPlace"));
    titles.append(tags);
    const close = el("button", "job-popup-close", "×");
    close.type = "button";
    close.setAttribute("aria-label", "Close");
    close.addEventListener("click", () => dialog.close());
    box.append(titles, close);
    return box;
  }

  function draw() {
    if (!openId || !dialog.open) return;
    const item = CD.boardItems().find((i) => i.job.job_id === openId);
    if (!item) { dialog.close(); return; }  // skipped or removed
    const now = JSON.stringify([item, CD.working[openId] || null]);
    if (now === shown) return;
    shown = now;
    const body = el("div", "job-popup-body");
    body.append(...CD.jobDetails(item));
    dialog.replaceChildren(head(item), body);
  }

  CD.openJob = (item) => {
    openId = item.job.job_id;
    shown = "";
    dialog.showModal();
    draw();
  };
  CD.draw.jobPopup = draw;

  dialog.addEventListener("click", (event) => { if (event.target === dialog) dialog.close(); });  // the backdrop
  dialog.addEventListener("close", () => { openId = null; shown = ""; });
})();
