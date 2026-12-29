"""Turning a posting's HTML into plain text, and finding the pay range in it.

Descriptions are kept and shown only as plain text: no tag from a job board
ever reaches the page.
"""

import html
import re
from html.parser import HTMLParser

BLOCKS = {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "ul", "ol", "tr"}


class _Text(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag in BLOCKS:
            self.parts.append("\n")

    def handle_data(self, data):
        self.parts.append(data)


def plain(markup: str) -> str:
    """The text of `markup`, with a line break for each block. Greenhouse escapes its
    HTML once more (&lt;p&gt;), so it is unescaped first."""
    parser = _Text()
    parser.feed(html.unescape(markup))
    text = "".join(parser.parts)
    return re.sub(r"\n\s*\n+", "\n\n", re.sub(r"[ \t\xa0]+", " ", text)).strip()


# "$180,000 - $230,000", "$180K–$230K", "$180,000 to $230,000 USD"
PAY = re.compile(r"\$\s?(\d{2,3}(?:,\d{3})+|\d{2,3}(?:\.\d)?\s?[kK])\s*(?:-|–|—|to)\s*\$?\s?(\d{2,3}(?:,\d{3})+|\d{2,3}(?:\.\d)?\s?[kK])")


def pay_range(text: str) -> str:
    """The first pay range written in `text`, as written, or ""."""
    found = PAY.search(text)
    return f"${found[1].replace(' ', '')} – ${found[2].replace(' ', '')}" if found else ""
