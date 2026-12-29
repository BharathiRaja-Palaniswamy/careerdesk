/* The tabs in a Ready job's popup: Application · Resume · People · Interview.

   Application  still open, the form's questions your answer bank can't answer, Apply and Skip
   Resume       how it was tailored to this posting, what it asks for that you have, the gaps, the PDF
   People       your connections there, grouped by role, with Draft message (people-groups.js)
   Interview    the interview process in the posting's own words (when it describes one), and
                searches for other candidates' experiences on Glassdoor, Blind, Reddit and LeetCode,
                which you open yourself (CareerDesk doesn't read those sites)
   The tab you pick is remembered for that job while the list refreshes. */

(() => {
  const { el } = CD;
  const chosen = {};  // job id -> the tab you picked

  function list(lines, kind) {
    const ul = el("ul", "why");
    lines.forEach((line) => ul.append(el("li", kind || "", line)));
    return ul;
  }

  function application(entry, actions) {
    const box = el("div", "tab-panel");
    box.append(el("p", "muted", entry.still_open === true ? "✓ Still open on the company's job board"
      : "Couldn't check it's still open (not a Greenhouse, Lever or Ashby job)"));
    if (entry.questions.length) {
      box.append(el("p", "label", "Questions to answer on the form"), list(entry.questions, "gap"),
        el("p", "muted", "Your answer bank (below the list) answers the rest. Long answers are yours to write on the form."));
    } else if (entry.still_open === true) {
      box.append(el("p", "muted", "Your answer bank answers every question on the form."));
    }
    box.append(actions);
    return box;
  }

  /** Each line Claude reworded: your words, then the posting's version. */
  function reworded(pairs) {
    const box = el("div", "reworded");
    box.append(el("p", "label", `Reworded for this posting (${pairs.length})`));
    pairs.forEach(({ before, after }) => {
      const pair = el("div", "pair");
      pair.append(el("p", "before", before), el("p", "after", after));
      box.append(pair);
    });
    return box;
  }

  function resume(entry) {
    const box = el("div", "tab-panel");
    box.append(el("p", "label", "Tailored to this posting (one page)"),
      list(entry.changes.length ? entry.changes : ["Nothing changed: your resume already fits this posting"]));
    if (entry.asked.length) box.append(el("p", "muted", `It asks for ${entry.asked.join(", ")}: all on your resume.`));
    if (entry.gaps.length) box.append(el("p", "muted", `It also asks for ${entry.gaps.join(", ")}: not on your profile, and not added.`));
    if (entry.reworded && entry.reworded.length) box.append(reworded(entry.reworded));
    box.append(el("p", "muted", entry.worded_by === "claude"
      ? "Lines chosen by code and reworded by Claude; every reworded line was checked against your profile."
      : "Every line is yours, word for word: only chosen and ordered."),
      CD.outLink("Resume PDF", `/api/review/${encodeURIComponent(entry.job.job_id)}/resume`));
    return box;
  }

  function interview(entry) {
    const { company, role } = entry.job;
    const box = el("div", "tab-panel");
    box.append(el("p", "label", "Interview process"));
    box.append(entry.interview.length ? list(entry.interview)
      : el("p", "muted", "The posting doesn't describe its interview process. Most don't: ask the recruiter when they reach out."));
    box.append(el("p", "label", "Other candidates' experiences"),
      el("p", "muted", "Searches you open yourself: CareerDesk doesn't read these sites."));
    const links = el("div", "link-row");
    [["Glassdoor", "glassdoor.com"], ["Blind", "teamblind.com"], ["Reddit", "reddit.com"], ["LeetCode", "leetcode.com"]]
      .forEach(([name, site]) => links.append(CD.outLink(name,
        `https://www.google.com/search?q=${encodeURIComponent(`site:${site} ${company} ${role} interview`)}`)));
    box.append(links, el("p", "muted", "When a recruiter replies, move the job to Interview on the Applications board for a prep plan."));
    return box;
  }

  /** The tab bar and the open tab's panel, for a Ready entry. `actions`: its Apply and Skip buttons. */
  CD.reviewTabs = (entry, actions) => {
    const id = entry.job.job_id;
    const tabs = [
      ["application", `Application${entry.questions.length ? ` · ${entry.questions.length} to answer` : ""}`],
      ["resume", "Resume"],
      ["people", `People${entry.known ? ` · ${entry.known}` : ""}`],
      ["interview", "Interview"],
    ];
    const panels = { application: () => application(entry, actions), resume: () => resume(entry),
                     people: () => { const box = el("div", "tab-panel"); box.append(...CD.peopleSection(entry)); return box; },
                     interview: () => interview(entry) };
    const bar = el("div", "tab-bar");
    bar.setAttribute("role", "tablist");
    const holder = el("div");
    function show(key) {
      chosen[id] = key;
      bar.querySelectorAll("button").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.tab === key)));
      holder.replaceChildren(panels[key]());
    }
    tabs.forEach(([key, label]) => {
      const tab = el("button", "tab", label);
      tab.type = "button";
      tab.dataset.tab = key;
      tab.setAttribute("role", "tab");
      tab.addEventListener("click", () => show(key));
      bar.append(tab);
    });
    show(chosen[id] || "application");
    return [bar, holder];
  };
})();
