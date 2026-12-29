"""Your resume as a PDF: the resume version for a job's track, printed by a headless browser.

The words are exactly the version's (profile/versions.py): the same lines, only ordered
for the track. Every value is escaped, so nothing in your profile can act as HTML.
Tailoring to one posting (module 3) will change which lines lead; it will still only use yours.
"""

from html import escape
from pathlib import Path

from ..profile.versions import Version

STYLE = Path(__file__).with_name("resume.css")


def _dates(start: str, end: str | None) -> str:
    def month(value: str) -> str:
        year, number = value.split("-")
        return f"{['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'][int(number) - 1]} {year}"
    return f"{month(start)} – {month(end) if end else 'Present'}"


def html(version: Version) -> str:
    """The resume as one HTML page, with its style inside (the PDF needs no other file)."""
    parts = [f"<h1>{escape(version.name)}</h1>"] + ([f"<p class='title'>{escape(version.title)}</p>"] if version.title else [])
    parts += [f"<p class='contact'>{escape(' · '.join(version.contact))}</p>",
              "<h2>Summary</h2>", f"<p>{escape(version.summary)}</p>",
              "<h2>Skills</h2>", f"<p class='skills'>{escape(' · '.join(version.skills))}</p>", "<h2>Experience</h2>"]
    for job in version.jobs:
        parts.append(f"<p class='role'><span>{escape(job.title)}, {escape(job.company)} · {escape(job.location)}</span>"
                     f"<span>{escape(_dates(job.start, job.end))}</span></p>")
        parts.append("<ul>" + "".join(f"<li>{escape(b.text)}</li>" for b in job.bullets) + "</ul>")
    if version.projects:
        parts.append("<h2>Projects</h2>")
        for project in version.projects:
            link = f" · {escape(project.link)}" if project.link else ""
            parts.append(f"<p class='role'><span>{escape(project.name)}{link}</span><span></span></p>")
            parts.append("<ul>" + "".join(f"<li>{escape(b.text)}</li>" for b in project.bullets) + "</ul>")
    parts.append("<h2>Education</h2>")
    parts += [f"<p>{escape(e.degree)}, {escape(e.school)}, {escape(e.location)} · {escape(e.finished[:4])}</p>"
              for e in version.education]
    return (f"<!doctype html><html lang='en'><head><meta charset='utf-8'><title>{escape(version.name)}</title>"
            f"<style>{STYLE.read_text(encoding='utf-8')}</style></head><body>{''.join(parts)}</body></html>")


def make_pdf(version: Version, path: Path) -> Path:
    """Write the resume to `path` as a PDF, with a headless browser (no window, no network)."""
    from playwright.sync_api import sync_playwright  # only needed here

    path.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.route("**/*", lambda route: route.abort())  # the page needs nothing from the internet
        page.set_content(html(version))
        page.pdf(path=str(path), format="Letter", print_background=True)
        browser.close()
    return path
