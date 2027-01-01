/* Resume generator: the points of one job or project, as a list you tick and reorder.

   CD.builderPart(part, changed, track) -> a card. Each line: ☑ use it · ↑ ↓ move it. Ticked lines print in
   their order here; unticked ones stay listed below them, so nothing from your profile is ever lost.
   "Add a point": your own words, added to that job or project in your profile (POST /api/builder/point, D43),
   with an optional Polish first (POST /api/builder/polish: checked against your profile).
   `changed()` is called after every tick or move, so the generator can redraw its counts. */

(() => {
  const { el } = CD;

  function move(lines, from, to) {
    if (to < 0 || to >= lines.length) return;
    const [line] = lines.splice(from, 1);
    lines.splice(to, 0, line);
  }

  function addPoint(part, changed, track) {
    const form = el("form", "add-point");
    const input = el("input");
    input.placeholder = "Add a point in your own words";
    input.maxLength = 300;
    const polish = el("button", "btn quiet small", "Polish");
    polish.type = "button";
    const add = el("button", "btn ghost small", "Add");
    const status = el("span", "muted small");
    polish.addEventListener("click", async () => {
      if (!input.value.trim()) return;
      polish.disabled = true;
      try {
        const { changes, notes } = await CD.builderPost("/api/builder/polish", { lines: [input.value.trim()] });
        if (changes.length) input.value = changes[0].after;
        status.textContent = changes.length ? "Polished: edit it as you like, then Add." : notes[0] || "It already reads well.";
      } catch (failed) { status.textContent = failed.message; }
      polish.disabled = false;
    });
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const text = input.value.trim();
      if (text.length < 3) return;
      add.disabled = true;
      try {
        const added = await CD.builderPost("/api/builder/point", { kind: part.kind, index: part.index, text, track });
        part.lines.unshift({ text: added.text, picked: true });
        changed();
      } catch (failed) { status.textContent = failed.message; add.disabled = false; }
    });
    form.append(input, polish, add, status);
    return form;
  }

  CD.builderPart = (part, changed, track) => {
    const box = el("section", "card builder-part");
    const head = el("div", "job-head");
    const ticked = part.lines.filter((l) => l.picked).length;
    head.append(el("p", "title", part.heading), el("p", "muted dates", [part.dates, `${ticked} of ${part.lines.length}`].filter(Boolean).join(" · ")));
    box.append(head);

    const list = el("ol", "points");
    part.lines.forEach((line, i) => {
      const row = el("li", `point${line.picked ? "" : " off"}`);
      const tick = el("input");
      tick.type = "checkbox";
      tick.checked = line.picked;
      tick.setAttribute("aria-label", "Use this point");
      tick.addEventListener("change", () => { line.picked = tick.checked; changed(); });
      const text = el("span", "point-text", line.text);
      const up = el("button", "btn quiet tiny", "↑");
      const down = el("button", "btn quiet tiny", "↓");
      [up, down].forEach((b) => { b.type = "button"; });
      up.setAttribute("aria-label", "Move up");
      down.setAttribute("aria-label", "Move down");
      up.addEventListener("click", () => { move(part.lines, i, i - 1); changed(); });
      down.addEventListener("click", () => { move(part.lines, i, i + 1); changed(); });
      row.append(tick, text, up, down);
      list.append(row);
    });
    box.append(list, addPoint(part, changed, track));
    return box;
  };
})();
