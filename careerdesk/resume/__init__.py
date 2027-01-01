"""Every resume CareerDesk makes, in one place. Your profile is the pool of facts; a resume is built from it.

    rules.py            every rule a resume follows: titles, what counts as a result, line limits, one page,
                        what Claude may change or add (read by all the files below)
    choose.py           which of your lines lead for a track or posting, which are left out, what changed, gaps
    writer.py           Claude writes the summary for a posting and the lines in one voice; code checks every line
    onepage.py          choose, word, print; shorten until it fits on one page
    pdf.py              a resume as a PDF (resume.css), printed by a headless browser
    generator.py        the resume generator: your lines for a title, code's choice ticked, built from what you pick
    tailor_routes.py    POST /api/tailor (Add a posting: preview), POST /api/tailor/pdf
    saved.py            your profile resumes: one per title, kept (data/private/resumes/) to preview and download
    generator_routes.py POST /api/builder/draft, /api/builder/save; GET /api/resumes, /api/resumes/{slug}/pdf
"""
