"""The fit score, 0 to 100, worked out by code from your profile and the posting, with its reasons.

    start              55
    title              +15 when the title names your track; +5 when only the description does
    your skills        +4 for each of your skills for this track that the posting asks for (up to +20)
    level              +5 senior; staff and principal add nothing and note a stretch
    where              +5 remote in the US or the Bay Area (every shown job is one of these)
    gaps               -3 for each technology it asks for that isn't in your profile (up to -9)

80 and up is a strong fit, 60 to 79 a stretch; under 60 is hidden. Every number
on the card comes with the words that earned it, so a score is never a mystery.
"""

import re

from pydantic import BaseModel

from ..profile.model import TRACK_NAMES, Profile
from .model import Posting
from .rules import SENIOR, STAFF, TRACK_TITLES, place

# How a skill in your profile may be written in a posting, when it isn't simply its own name.
ALIASES = {
    "JavaScript (ES6)": ["javascript", "es6"], "Node.js": ["node.js", "nodejs", "node"],
    "LLMs": ["llm", "llms", "large language model"], "Evals and LangSmith": ["evals", "evaluation", "langsmith"],
    "Micro frontends": ["micro frontend", "micro-frontend", "microfrontend"], "RAG": ["rag", "retrieval"],
}
# Technologies a posting may ask for that, when you don't have them, count as a gap. Matched with
# their capitals, so the words "rust" or "spark" in a sentence don't count. Go is left out: as a
# word it is everywhere ("go beyond"), and Go roles nearly always also say "Golang".
OTHER_TECH = ["Golang", "Rust", "C++", "Kotlin", "Swift", "Scala", "Ruby", "Rails", "Elixir", "PHP",
              "GraphQL", "Kafka", "Spark", "PyTorch", "TensorFlow", "Terraform", "Vue", "Angular", "Svelte", "C#"]


class Fit(BaseModel):
    score: int
    fit: str  # "strong", "stretch" or "low"
    why: list[str]
    gaps: list[str]


def _asks(text: str, words: list[str], capitals: bool = False) -> bool:
    flags = 0 if capitals else re.I
    return any(re.search(rf"(?<![\w+#]){re.escape(w)}(?![\w+#])", text, flags) for w in words)


def fit(posting: Posting, track: str, profile: Profile) -> Fit:
    score, why, gaps = 55, [], []
    if any(name == track and words.search(posting.title) for name, words in TRACK_TITLES):
        score += 15
        why.append(f"The title fits your {TRACK_NAMES[track]} track")
    else:
        score += 5
        why.append(f"The description is mostly {TRACK_NAMES[track]} work")

    yours = [s for s in profile.skills if track in s.tracks]
    asked = [s.name for s in yours if _asks(posting.description, ALIASES.get(s.name, [s.name]))]
    score += min(20, 4 * len(asked))
    if asked:
        why.append(f"Asks for {', '.join(asked[:5])}: on your resume")

    if STAFF.search(posting.title):
        gaps.append("Staff level: wider scope than your current role")
    elif SENIOR.search(posting.title):
        score += 5

    where = place(posting)
    score += 5
    why.append("Remote in the US" if where == "remote" else f"{posting.setup.capitalize() or 'In person'} in the Bay Area")

    have = {s.name.lower() for s in profile.skills}
    missing = [t for t in OTHER_TECH if t.lower() not in have and _asks(posting.description, [t], capitals=True)]
    for tech in missing[:3]:
        score -= 3
        gaps.append(f"Asks for {tech}")

    score = max(0, min(100, score))
    return Fit(score=score, fit="strong" if score >= 80 else "stretch" if score >= 60 else "low", why=why, gaps=gaps)
