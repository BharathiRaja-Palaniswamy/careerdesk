"""Checking that text Claude wrote claims nothing your own words don't.

Claude may rephrase; it may not add facts. A sentence fails when it has:
    a number      that isn't in the source ("40%", "11M", "3x", "2019")
    a technology  from the known lists (jobs/skills.py KNOWN_SKILLS, score.OTHER_TECH) the source doesn't mention
    a name        a capitalized word (a company, product, school, tool) that the source never uses;
                  a hyphenated word is checked part by part ("LangGraph-based" is fine when LangGraph is yours)
The source is your profile plus what you typed: what you tell CareerDesk is true is a source.
Each problem is named, so you see exactly why a change was left out.
"""

import re

from ..jobs.score import OTHER_TECH
from ..jobs.skills import KNOWN_SKILLS

TECH = list(dict.fromkeys(KNOWN_SKILLS + OTHER_TECH))

# Capitalized words that are just English or resume words, never claims on their own.
PLAIN = set("""I A An The And Or But For With In On At To Of By From As My Our Your This That These Those It Its
We You He She They Built Led Developed Engineered Designed Delivered Created Drove Improved Reduced Increased Owned
Shipped Launched Scaled Modernized Introduced Integrated Mentored Partnered Established Directed Optimized Refactored
Released Contributed Guided Supported Senior Staff Principal Software Engineer Engineering Frontend Full Stack
Full-stack Product Products Team Teams AI LLM LLMs API APIs UI UX Web Mobile Data Platform Platforms Customer
Customers Small Business Businesses Marketing Campaign Campaigns Agent Agents Insights Results Experience Years
Summary""".split())


def _numbers(text: str) -> set[str]:
    return {n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


def problems(text: str, source: str) -> list[str]:
    """Why `text` claims more than `source`, as readable reasons; [] when it is supported."""
    found = []
    missing_numbers = sorted(_numbers(text) - _numbers(source))
    if missing_numbers:
        found.append(f"the number{'s' if len(missing_numbers) > 1 else ''} {', '.join(missing_numbers)} "
                     f"{'aren' if len(missing_numbers) > 1 else 'isn'}'t in your profile")
    lower_source = source.lower()
    for tech in TECH:
        if re.search(rf"(?<![\w+#]){re.escape(tech)}(?![\w+#])", text) and tech.lower() not in lower_source:
            found.append(f"{tech} isn't in your profile")
    # a capitalized word starting a sentence or a line ("Would you…" after a blank line) isn't a name
    words = re.findall(r"(?<![.!?]\s)(?<!^)\b[A-Z][A-Za-z0-9.+#-]{2,}", re.sub(r"([.!?])\s+", r"\1 ", text), re.M)
    parts = {part.rstrip(".") for word in words for part in word.split("-")  # "Acme." ends a sentence: "Acme"
             if part[:1].isupper() and len(part.rstrip(".")) > 2}
    for name in sorted(parts):
        if name not in PLAIN and name.lower() not in lower_source:
            found.append(f"“{name}” isn't in your profile")
    return found
