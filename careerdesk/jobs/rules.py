"""Your rules, applied by code to every posting, in two steps.

1. Is it your kind of role? (track)  Most postings on a company board are not:
   sales, design, backend, mobile... Those are dropped before they are kept at
   all, so they never crowd the Hidden tab. A title containing frontend, full stack,
   software engineer or forward deployed is always yours, whatever else it says (ALWAYS_YOURS);
   other titles are yours when they say AI, full-stack (Product Engineer) or frontend and nothing
   on the off-track list. The track comes from the title's words, else the description
   (mostly frontend or AI work), else Full-stack.

2. Does it pass your rules? (hidden_reason)  A role that is yours but breaks a
   rule is kept and hidden, with the reason, so you can see it and still choose it:
     location     remote in the US, or hybrid or on-site in the Bay Area
     sponsorship  when your profile says you need visa sponsorship (preferences.needs_sponsorship),
                  the posting must not say it can't sponsor one
     level        senior or staff; not junior, mid (II) or a manager role
     research     research and scientist roles (training models) are not your track
     ML modeling  "Machine Learning Engineer" roles on ranking, ads, search or training are
                  model work, not product AI; they stay hidden unless the title says LLM,
                  generative or applied AI, or agents
"""

import re
from datetime import date

from .model import Posting

# An engineer's title: "Engineering" alone isn't one ("Counsel, Product & Engineering").
ENGINEERING = re.compile(r"\b(engineer|developer|swe|member of technical staff)\b", re.I)
OFF_TRACK = re.compile(r"\b(backend|back-end|back end|infrastructure|infra|data engineer|ios|android|mobile|security|infosec|appsec|"
                       r"sre|site reliability|devops|embedded|firmware|hardware|network|kernel|compiler|gpu|"
                       r"solutions|sales|support|field|customer|deployment|test|qa|manufacturing|"
                       r"mechanical|electrical|systems|database|storage|platform reliability|"
                       r"asic|rtl|chip|silicon|fpga|pcb|analog|physical design|verification|package design|noc)\b", re.I)
TRACK_TITLES = [
    ("ai", re.compile(r"\b(ai|ml|llm|genai|gen ai|machine learning|applied ai|agents?|inference|research)\b", re.I)),
    ("fullstack", re.compile(r"\b(full[ -]?stack|product engineer(ing)?|forward[ -]deployed)\b", re.I)),
    ("frontend", re.compile(r"\b(front[ -]?end|ui|ux|web|react|design engineer)\b", re.I)),
]
ALWAYS_YOURS = re.compile(r"\b(front[ -]?end|full[ -]?stack|software engineer|forward[ -]deployed)\b", re.I)
FRONTEND_WORDS = re.compile(r"\b(react|typescript|css|front[ -]?end|next\.js|javascript)\b", re.I)
AI_WORDS = re.compile(r"\b(llms?|rag|agents?|prompt|evals?|langchain|embeddings|generative ai)\b", re.I)

BAY_AREA = re.compile(
    r"\b(san francisco|sf|bay area|oakland|berkeley|emeryville|alameda|san jose|palo alto|mountain view|sunnyvale|"
    r"santa clara|menlo park|redwood city|san mateo|foster city|burlingame|south san francisco|san bruno|"
    r"millbrae|belmont|san carlos|cupertino|milpitas|fremont|hayward|newark|union city|walnut creek|pleasanton|"
    r"san ramon|livermore|los gatos|campbell|sausalito|san rafael|novato)\b", re.I)
NOT_US = re.compile(
    r"\b(canada|toronto|vancouver|montreal|uk|united kingdom|london|ireland|dublin|germany|berlin|munich|france|"
    r"paris|netherlands|amsterdam|spain|madrid|poland|warsaw|europe|emea|apac|latam|india|bangalore|bengaluru|"
    r"hyderabad|japan|tokyo|singapore|australia|sydney|mexico|brazil|israel|tel aviv|korea|seoul|switzerland|"
    r"zurich|sweden|stockholm|denmark|portugal|lisbon|argentina|colombia|philippines|european union)\b", re.I)
NO_SPONSORSHIP = re.compile(
    r"(unable to sponsor|not able to sponsor|cannot sponsor|can't sponsor|can not sponsor|will not sponsor|"
    r"won't sponsor|do not sponsor|does not sponsor|not (?:be )?(?:able to )?(?:provide|offer) (?:visa )?sponsorship|"
    r"without (?:the need for )?(?:current or future )?(?:visa )?sponsorship|no visa sponsorship|"
    r"sponsorship is not available|must be a u\.?s\.? citizen|u\.?s\.? citizenship (?:is )?required|"
    r"security clearance)", re.I)
JUNIOR = re.compile(r"\b(intern|internship|new grad|graduate|junior|jr\.?|entry|early[ -]career|associate|apprentice)\b|\b(i|ii)\b\s*$|\bengineer (i|ii)\b", re.I)
MANAGER = re.compile(r"\b(manager|director|head of|vp|vice president|chief)\b", re.I)
SENIOR = re.compile(r"\b(senior|sr\.?|staff|lead|principal)\b", re.I)
STAFF = re.compile(r"(?<!technical )\b(staff|principal)\b", re.I)  # "Member of Technical Staff" is a title, not a level
ML_MODELING = re.compile(r"\b(machine learning|ml)\b", re.I)
PRODUCT_AI = re.compile(r"\b(llms?|genai|gen ai|generative|applied ai|agents?|ai product)\b", re.I)
US = re.compile(r"\b(us|u\.s\.?|usa|united states|north america|americas)\b", re.I)
POSTED_WITHIN_DAYS = 30  # D44: up to 30 days; at a company with several fitting roles, the newest comes first


def track(posting: Posting) -> str:
    """ "frontend", "fullstack" or "ai" when the role is your kind of work, else ""."""
    title = posting.title
    always = ALWAYS_YOURS.search(title)
    if not always and (not ENGINEERING.search(title) or OFF_TRACK.search(title)):
        return ""
    for name, words in TRACK_TITLES:
        if words.search(title):
            return name
    if always:  # e.g. a plain "Software Engineer": the description decides, else Full-stack
        frontend = len(FRONTEND_WORDS.findall(posting.description))
        ai = len(AI_WORDS.findall(posting.description))
        if max(frontend, ai) >= 3:
            return "ai" if ai > frontend else "frontend"
        return "fullstack"
    return ""


def place(posting: Posting) -> str:
    """Where the role may be done, in your terms: "remote", "bay area", or "" when it fits neither rule."""
    places = [p.strip() for p in re.split(r";|\||/", posting.location) if p.strip()] or [""]
    abroad = bool(NOT_US.search(posting.location))  # a bare "Remote" next to other countries isn't US-only
    for one in places:
        remote = posting.setup == "remote" or "remote" in one.lower()
        us = bool(US.search(one)) or (not abroad and posting.country in ("", "US", "USA", "United States"))
        if remote and not NOT_US.search(one) and us:
            return "remote"
        if BAY_AREA.search(one):
            return "bay area"
    return ""


def hidden_reason(posting: Posting, today: date, needs_sponsorship: bool,
                  max_age_days: int | None = POSTED_WITHIN_DAYS) -> str:
    """Why this role is hidden, or "" when it passes every rule. `max_age_days=None` skips the age rule
    (Trending: a role still on the company's own board is open, whenever it was posted)."""
    if not place(posting):
        return f"Location: {posting.location or 'not given'} (not remote in the US, not the Bay Area)"
    if needs_sponsorship and NO_SPONSORSHIP.search(posting.description):
        return "The posting says it can't sponsor a visa"
    if MANAGER.search(posting.title):
        return "A manager role"
    if JUNIOR.search(posting.title):
        return "Below senior level"
    if re.search(r"\b(research|scientist)\b", posting.title, re.I):
        return "Research role: model training, not product work"
    if ML_MODELING.search(posting.title) and not PRODUCT_AI.search(posting.title):
        return "Machine learning modeling (ranking, training), not product AI work"
    if max_age_days is not None and posting.posted and (today - date.fromisoformat(posting.posted)).days > max_age_days:
        return f"Posted more than {max_age_days} days ago"
    return ""
