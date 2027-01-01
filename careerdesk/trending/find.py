"""Finding trending companies: what tech is talking about and who is hiring, then each company's own source.

    find(profile, problems)  [(Pick, Source)]: 6 Tavily searches (6 credits), Claude's pick of up to 20 companies
                             (pick.py, one call), then each company's board or careers page (sources.py)

It runs only from feed.refill, inside the Jobs Refresh (one at a time: jobs/guard.py). A search that fails is
said in `problems`; the first one failing (no key, no credits) raises tavily.Unavailable, since none would work.
"""

from ..profile.model import Profile
from . import tavily
from .pick import Pick, pick
from .sources import Source, own_sources

# Where people in tech talk about companies (Tavily searches its own index; CareerDesk reads none of these sites).
TECH_TALK = ["news.ycombinator.com", "techcrunch.com", "producthunt.com", "reddit.com", "news.crunchbase.com", "x.com"]
SEARCHES = [  # hiring now (3), then trending (3)
    ("AI companies hiring software engineers San Francisco", {"time_range": "month"}),
    ("fast growing tech companies hiring software engineers Bay Area", {"time_range": "month"}),
    ("remote-first tech companies hiring software engineers United States", {"time_range": "month"}),
    ("San Francisco AI startup raises funding", {"topic": "news", "time_range": "week"}),
    ("trending startup San Francisco", {"time_range": "week", "include_domains": TECH_TALK}),
    ("fastest growing startups Bay Area hiring engineers", {"time_range": "month", "include_domains": TECH_TALK}),
]


def _search(problems: list[str]) -> list[tavily.Result]:
    results, seen = [], set()
    for n, (query, options) in enumerate(SEARCHES):
        try:
            found = tavily.search(query, max_results=20, **options)
        except tavily.Unavailable as reason:
            if n == 0:
                raise
            problems.append(f"A trending search didn't work: {reason}")
            continue
        for r in found:
            if r.url not in seen:
                seen.add(r.url)
                results.append(r)
    return results


def find(profile: Profile, problems: list[str]) -> list[tuple[Pick, Source]]:
    """Raises tavily.Unavailable or client.Unavailable when finding can't start."""
    results = _search(problems)
    picks = pick(results, profile) if results else []
    sources = own_sources([p.name for p in picks], problems)
    return [(p, sources[p.name]) for p in picks if p.name in sources]
