/* Resume generator: the points of one job or project, as a list you tick and reorder.

   CD.builderPart(part, changed) -> a card. Each line: ☑ use it · ↑ ↓ move it. Ticked lines print in
   their order here; unticked ones stay listed below them, so nothing from your profile is ever lost.
   `changed()` is called after every tick or move, so the generator can redraw its counts. */

(() => {
  const { el } = CD;

  function move(lines, from, to) {
    if (to < 0 || to >= lines.length) return;
    const [line] = lines.splice(from, 1);
    lines.splice(to, 0, line);
  }

  CD.builderPart = (part, changed) => {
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
    box.append(list);
    return box;
  };
})();
