/* The resume generator's step 2 (docs/PLAN.md D43): the title's summary and a one-voice polish of your points.

   CD.builderSummary(draft)          the summary, yours to edit, with "Write for this title" (POST /api/builder/summary)
   CD.builderPolish(draft, redraw)   "Polish ticked lines" (POST /api/builder/polish): each suggested rewording with a
                                     box (ticked), then "Use the ticked wording" (POST /api/builder/accept): those lines
                                     change in your profile and here
   CD.builderPost(url, body)         the JSON answer, or an Error with the server's reason
   Claude's text is checked against your profile on the server; your own edits are yours. */

(() => {
  const { el } = CD;

  CD.builderPost = async (url, body) => {
    const response = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) throw new Error(typeof data.detail === "string" ? data.detail : "That didn't work. Try again.");
    return data;
  };

  const ticked = (draft) => draft.parts.flatMap((p) => p.lines.filter((l) => l.picked).map((l) => l.text));

  CD.builderSummary = (draft) => {
    const box = el("section", "card");
    const text = el("textarea", "builder-summary");
    text.rows = 3;
    text.maxLength = 400;
    text.value = draft.summary;
    text.addEventListener("input", () => { draft.summary = text.value; });
    const status = el("span", "muted small");
    const write = el("button", "btn ghost small", "Write for this title");
    write.type = "button";
    write.addEventListener("click", async () => {
      write.disabled = true;
      status.textContent = "Writing…";
      try {
        draft.summary = text.value = (await CD.builderPost("/api/builder/summary", { title: draft.title, lines: ticked(draft) })).summary;
        status.textContent = "Written from your profile's facts: edit it as you like.";
      } catch (failed) { status.textContent = failed.message; }
      write.disabled = false;
    });
    const row = el("div", "actions");
    row.append(write, status);
    box.append(el("p", "label", `Summary for ${draft.title}`), text, row);
    return box;
  };

  function replace(draft, before, after) {
    draft.parts.forEach((p) => p.lines.forEach((l) => { if (l.text === before) l.text = after; }));
  }

  CD.builderPolish = (draft, redraw) => {
    const box = el("section", "card builder-polish");
    const out = el("div", "builder-polish-out");
    const go = el("button", "btn ghost", "Polish ticked lines");
    go.type = "button";
    go.addEventListener("click", async () => {
      go.disabled = true;
      out.replaceChildren(el("p", "muted", "Polishing…"));
      try {
        const { changes, notes } = await CD.builderPost("/api/builder/polish", { lines: ticked(draft) });
        const picks = changes.map((c) => {
          const row = el("label", "approve-diff polish-row");
          const keep = el("input");
          keep.type = "checkbox";
          keep.checked = true;
          const words = el("span");
          words.append(el("p", "approve-before", c.before), el("p", "approve-after", c.after));
          row.append(keep, words);
          return { row, keep, change: c };
        });
        const use = el("button", "btn", "Use the ticked wording");
        use.type = "button";
        use.addEventListener("click", async () => {
          const chosen = picks.filter((p) => p.keep.checked).map((p) => p.change);
          if (!chosen.length) { out.replaceChildren(); return; }
          use.disabled = true;
          try {
            await CD.builderPost("/api/builder/accept", { changes: chosen });
            chosen.forEach((c) => replace(draft, c.before, c.after));
            redraw();
          } catch (failed) { out.append(el("p", "warn", failed.message)); use.disabled = false; }
        });
        out.replaceChildren(...(changes.length ? [...picks.map((p) => p.row), use] : [el("p", "muted", "Your lines already read in one voice.")]),
          ...notes.map((n) => el("p", "muted small", n)));
      } catch (failed) { out.replaceChildren(el("p", "warn", failed.message)); }
      go.disabled = false;
    });
    box.append(el("p", "label", "One voice"), el("p", "muted small",
      "Claude rewords your ticked lines so they read alike (checked against your profile). The wording you use replaces those lines in your profile."),
      go, out);
    return box;
  };
})();
