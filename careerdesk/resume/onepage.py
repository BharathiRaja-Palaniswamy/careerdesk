"""A tailored resume PDF that fits on one page, worded for the posting.

    1. code chooses and orders your lines (choose.py)
    2. Claude rewords them for the posting, checked line by line (writer.py), once
    3. make the PDF; if it runs over one page, keep one line fewer in the jobs that keep the most
       and make it again, reusing step 2's wording (a shorter version keeps a subset of the lines)
At most MAX_PAGE_TRIES tries, so it always ends: if it still doesn't fit, the last PDF is used and the
changes say so. Without Claude, step 2 keeps your own wording.
"""

import re
from pathlib import Path
from typing import Callable

from ..profile.model import Profile
from .choose import Tailored, shorter, tailor
from .pdf import make_pdf
from .rules import KEEP, MAX_PAGE_TRIES
from .writer import Wording, reworded, write

Write = Callable[..., Wording]


def pages(path: Path) -> int:
    """How many pages a PDF has, from its page objects."""
    return len(re.findall(rb"/Type\s*/Page(?![s\w])", path.read_bytes()))


def one_page(profile: Profile, track: str, posting: str, path: Path, word: Write = write) -> Tailored:
    keep, wording = KEEP, None
    for _ in range(MAX_PAGE_TRIES):
        made = tailor(profile, track, posting, keep)
        if wording is None:
            wording = word(made.version, posting, profile)
        final = reworded(made.version, wording)
        make_pdf(final, path)
        fewer = shorter(keep)
        if pages(path) <= 1 or fewer is None:
            break
        keep = fewer
    on_page = {b.text for part in final.jobs + final.projects for b in part.bullets}
    made.reworded = [{"before": old, "after": new} for old, new in wording.lines.items() if new in on_page]
    if wording.summary:
        made.reworded.insert(0, {"before": made.version.summary, "after": wording.summary})
    made.version, made.worded_by = final, wording.by
    made.changes = wording.notes + made.changes
    if pages(path) > 1:
        made.changes.append("Still a little over one page: consider removing an older role on your profile")
    return made
