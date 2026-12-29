/* StarPlace screen (wireframe, mock data): companies you'd love to work at.

   Add one by name or careers-page link. For real (module 2), the app finds which
   job system the page runs on (Greenhouse, Lever, Ashby, Workday) and reads its
   public API daily; an own page goes through the safe reader. In the mock, a new
   company is shown as "checking" and nothing is fetched. */

(() => {
  const { el, state } = CD;
  const list = document.getElementById("star-list");
  const form = document.getElementById("star-form");
  const input = document.getElementById("star-input");

  /** A company from what you typed: a careers link gives its name from the address, else the name as typed. */
  function company(typed) {
    let name = typed;
    let careers = "";
    try {
      const url = new URL(typed);
      if (url.protocol !== "https:") return { error: "Use an https:// link." };
      careers = url.href;
      const parts = url.pathname.split("/").filter(Boolean);
      name = (parts[0] || url.hostname.split(".")[0]).replace(/[-_]/g, " ");
      name = name.replace(/\b\w/g, (c) => c.toUpperCase());
    } catch {
      // not a link: a company name
    }
    return { name, careers, system: "Checking…", matching: 0, open: 0, h1b_filings: null, checked: "Not yet", note: "" };
  }

  function card(c) {
    const box = el("article", "card star-card");
    const head = el("div", "star-head");
    const title = el("div");
    title.append(el("p", "title", `★ ${c.name}`), el("p", "meta", c.careers || "Careers page: found on the first check"));
    const remove = el("button", "btn quiet", "Unstar");
    remove.type = "button";
    remove.addEventListener("click", () => { state.stars = state.stars.filter((s) => s !== c); CD.changed(); });
    head.append(title, remove);

    const facts = el("div", "chips");
    facts.append(el("span", c.matching ? "chip strong" : "chip", `${c.matching} matching of ${c.open} open`),
      el("span", "chip", c.system),
      el("span", "chip", c.h1b_filings === null ? "H-1B: checking" : `H-1B: ${c.h1b_filings} filings last year`),
      el("span", "chip", `Checked: ${c.checked}`));
    box.append(head, facts);
    if (c.note) box.append(el("p", "muted note", c.note));
    return box;
  }

  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const typed = input.value.trim();
    if (!typed) return;
    const found = company(typed);
    if (found.error) { input.setCustomValidity(found.error); input.reportValidity(); return; }
    if (CD.starred(found.name)) { input.value = ""; return; }
    state.stars.push(found);
    input.value = "";
    CD.changed();
  });
  input.addEventListener("input", () => input.setCustomValidity(""));

  CD.draw.starplace = () => {
    list.replaceChildren(...(state.stars.length ? state.stars.map(card)
      : [el("p", "card muted", "No companies yet. Add one you'd love to work at.")]));
  };
})();
