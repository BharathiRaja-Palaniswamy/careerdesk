/* Versions, on the Profile screen: every saved version of your resume, newest first.
   View shows that version's resume (with Restore there); the newest is the current one.

   GET /api/profile/history -> [{number, note, saved}] */

(() => {
  const { el, json } = CD;
  const list = document.getElementById("history");
  let viewing = null;

  function row(version, current) {
    const item = el("li", `${current ? "current" : ""}${version.number === viewing ? " viewing" : ""}`);
    const text = el("span");
    text.append(el("span", "note", `v${version.number} · ${version.note}`), el("span", "muted", version.saved));
    item.append(text);
    if (current) item.append(el("span", "muted", "current"));
    else {
      const view = el("button", "", "View");
      view.type = "button";
      view.addEventListener("click", () => CD.profile.view(version.number));
      item.append(view);
    }
    return item;
  }

  async function refresh() {
    try {
      const versions = await json("/api/profile/history");
      list.replaceChildren(...versions.map((v, i) => row(v, i === 0)));
    } catch (failed) {
      list.replaceChildren(el("li", "muted", failed.message));
    }
  }

  // The profile tells us which version it shows, so the list marks it; a restore adds a version, so redraw.
  CD.profile.onRender = (number) => { viewing = number; refresh(); };
  CD.history = { refresh };
  refresh();
})();
