/* One job's card, for the Jobs screen (jobs.js).

   What the card shows, and where it comes from (mock data for now):
     seen on        every source the same job was found on, merged into one card
     +N similar     other roles at this company like this one, folded under the best
     pay            the range in the posting (California requires one)
     H-1B median    what the company filed for sponsored engineers in this kind of role (Department of Labor)
     layoffs        a California WARN layoff notice, when there is one
     company        the company's weight and its reasons (careerdesk/jobs/company.py)
     Adzuna         a card found through Adzuna carries its "Adzuna" link, as its terms ask,
                    and says its description is shortened
     Remotive       a card found through Remotive says "via Remotive" and links to the job's
                    Remotive page, as its terms ask
     links          Levels.fyi, Glassdoor and Blind: pages you open yourself.
                    CareerDesk never reads those sites (their terms forbid it).
   Not interested hides the job (it stays in the Hidden tab). People and drafts are in Applications. */

(() => {
  const { el, state } = CD;
  const TRACKS = { frontend: "Frontend", fullstack: "Full-stack", ai: "AI product" };
  const FIT = { strong: "Strong fit", stretch: "Stretch", low: "Low fit", skip: "Skipped" };

  /** Links to the company's pages on sites CareerDesk doesn't read. Their address formats are best guesses. */
  function lookups(company) {
    const slug = company.toLowerCase().replace(/[^a-z0-9]+/g, "-");
    const row = el("p", "lookups");
    row.append(CD.outLink("Levels.fyi", `https://www.levels.fyi/companies/${slug}/salaries`),
      CD.outLink("Glassdoor", `https://www.glassdoor.com/Search/results.htm?keyword=${encodeURIComponent(company)}`),
      CD.outLink("Blind", `https://www.teamblind.com/company/${encodeURIComponent(company.replace(/ /g, "-"))}`));
    return row;
  }

  function money(job) {
    const box = el("div", "money");
    if (job.company_why) {
      const company = job.company_why.length ? job.company_why.join(" · ") : "nothing notable yet";
      box.append(el("p", "", `Company ${job.company_score}: ${company}`));
    }
    if (job.shortened) box.append(el("p", "muted", "Shortened description: check sponsorship and details on the posting."));
    box.append(el("p", "", job.pay ? `Pay: ${job.pay} (posting)` : "Pay: not in the posting"));
    if (job.h1b_median) box.append(el("p", "muted", `H-1B wages filed: median ${job.h1b_median} for its computer jobs`));
    if (job.warn) box.append(el("p", "warn", `Watch: ${job.warn}`));
    box.append(lookups(job.company));  // no posting link here: you open it from Applications, once it's in Up next
    if (job.seen_on.includes("Adzuna")) {
      const credit = CD.outLink("Jobs by Adzuna", "https://www.adzuna.com");
      credit.className = "adzuna-credit";
      box.append(credit);
    }
    if (job.seen_on.includes("Remotive")) {
      const credit = CD.outLink("via Remotive", job.url);  // the job's own Remotive page
      credit.className = "source-credit";
      box.append(credit);
    }
    return box;
  }

  function chips(job) {
    const row = el("div", "chips");
    const hot = CD.trending.chip(job);
    if (hot) row.append(hot);
    if (job.new) row.append(el("span", "chip new", "New"));
    row.append(el("span", `chip ${job.fit}`, FIT[job.fit]), el("span", "chip", TRACKS[job.track]), el("span", "chip", job.setup),
      el("span", "chip", job.h1b_filings === null ? "H-1B: not imported yet"
        : job.h1b_filings ? `H-1B: ${job.h1b_filings.toLocaleString()} filings` : "H-1B: none on record"));
    if (job.similar) row.append(el("span", "chip", `+${job.similar} similar at ${job.company}`));
    return row;
  }

  /** "Not interested": the job is hidden (you'll find it in the Hidden tab). */
  function notInterested(job) {
    const hide = el("button", "btn quiet", "Not interested");
    hide.type = "button";
    hide.addEventListener("click", async () => {
      hide.disabled = true;
      await fetch("/api/jobs/not-interested", { method: "POST", headers: { "Content-Type": "application/json" },
                                                body: JSON.stringify({ job_id: job.id }) });
      await CD.loadJobs();
    });
    return hide;
  }

  function action(job, hidden) {
    if (CD.applied(job.id)) return el("span", "chip strong", "Applied");
    if (CD.inReview(job.id)) return el("span", "chip", "In Applications");
    const pick = el("button", hidden ? "btn quiet" : "btn ghost", hidden ? "Next in line anyway" : "Next in line");
    pick.type = "button";
    pick.title = "Put this role into Up next on the Applications board now";
    pick.addEventListener("click", () => { pick.disabled = true; CD.window.nextInLine(job); });
    return pick;
  }

  CD.jobCard = (job) => {
    const hidden = CD.hidden(job);
    const card = el("article", `card job${hidden ? " skipped" : ""}`);
    const main = el("div");
    const star = CD.starred(job.company) ? "★ " : "";
    main.append(el("p", "title", `${star}${job.role} · ${job.company}`),
      el("p", "meta", `${job.location} · ${job.posted_days}d ago · Seen on: ${job.seen_on.join(", ")}`), chips(job));
    const why = el("ul", "why");
    if (hidden) why.append(el("li", "", hidden));
    const whyNow = CD.trending.why(job);
    if (whyNow) why.append(whyNow);
    job.why.forEach((w) => why.append(el("li", "", w)));
    job.gaps.forEach((g) => why.append(el("li", "gap", g)));
    main.append(why, money(job));

    const side = el("div", "side");
    if (job.fit !== "skip") {
      // Fit score, 0 to 100: how well the job matches your profile. 80 and up is a strong fit, 60 to 79 a stretch.
      const score = el("div", "score-box");
      score.title = "How well this job matches your profile, out of 100";
      score.append(el("p", `score${job.fit === "stretch" ? " stretch" : ""}`, job.score), el("p", "label", "fit / 100"));
      side.append(score);
    }
    side.append(action(job, hidden));
    if (!hidden) side.append(notInterested(job));
    card.append(main, side);
    return card;
  };
})();
