/* Trending on the Jobs page (docs/PLAN.md D37): the label on a role at a trending company, its "why now" line,
   and what the last Refresh did about trending. The Jobs card and the refresh status each call this once;
   which companies are trending is decided on the server (careerdesk/trending/). */

(() => {
  const { el, outLink } = CD;

  CD.trending = {
    /** The "Trending" chip, or null for a role at another company. */
    chip(job) {
      if (!job.trending) return null;
      const chip = el("span", "chip trending", "Trending");
      chip.title = job.trending_why;
      return chip;
    },

    /** "Why now: …" with its source, for the card's reasons; or null. */
    why(job) {
      if (!job.trending || !job.trending_why) return null;
      const line = el("li", "trending-why");
      line.append(el("strong", "", "Why now: "), el("span", "", `${job.trending_why} `));
      if (job.trending_source) line.append(outLink("source", job.trending_source));
      return line;
    },

    /** A sentence for the refresh status: whether trending companies were found this time. */
    note(report) {
      const t = report.trending;
      if (!t) return "";
      if (t.off) return " Trending: off (no Tavily key).";
      if (t.ran) return ` Trending: ${t.companies} companies found (Tavily and Claude), ${t.boards_added} new boards added.`;
      return t.open ? ` Trending: ${t.open} open trending roles, so no new search.` : "";
    },
  };
})();
