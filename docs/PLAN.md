# CareerDesk plan

A job-search companion. It finds recent roles that fit, gets the resume ready for each, applies only
after you approve, and tracks every application. It runs on your own computer. The code is generic: who you
are, what you're looking for and your rules live in your own profile (data/private/, never committed); a
made-up sample profile (data/sample_profile.json) is used until you add yours.

## Tracks

| Track | Titles | Resume version leads with |
|---|---|---|
| Frontend | Frontend, UI, React, Web Engineer | High-traffic products, micro frontends, component library |
| Full-stack | Full Stack, Product, Software Engineer (Product) | End-to-end features: React, Node, Python, integrations |
| AI product | AI, Applied AI, LLM, AI Product Engineer | Production LLM work and AI side projects |

LinkedIn stays general across all three. The resume versions do the targeting. Your resume is the
base; for each position Claude rewrites it to fit, and adds experience the role asks for, which you
confirm (D29). Nothing unconfirmed is ever applied with.

## Rules (matching, module 2)

- Remote anywhere in the US; hybrid and on-site in the Bay Area only.
- Senior and staff.
- Sponsorship, when your profile says you need it (preferences.needs_sponsorship): a posting that says it
  can't sponsor is skipped. Each company's H-1B filings (Department of Labor disclosure data) are shown on its card.
- Posted in the last 14 days (changed from 7, which left too few). Target: at least 30 applications a week.

## Modules

| # | Module | State |
|---|---|---|
| 1 | Profile: your resume as facts, a summary, a resume version per track | Built (real data, no model calls) |
| — | Wireframe: every screen with mock data (web/app.html) | Built |
| 2 | Jobs: discovery and matching with the rules above | Built: a starter list (data/companies.json) plus companies discovered from HN "Who is hiring?" and Adzuna (with your key), each read from its own board; rules, fit score and company weight by code. H-1B data and WARN notices next |
| 3 | Add a posting: tailored resume, one-page PDF | Built: lines chosen and ordered for the posting by code (skills it asks for, its themes, measurable results); then reworded for the posting by Claude, every line checked against your profile (resume/writer.py; a failed line keeps your wording; without Claude, your wording); one page; what changed, before → after, and gaps listed; used by the review agent and Apply. Word download: later, if wanted |
| 4 | Applications board: apply on approval, track to an offer | Built: one Jira-like board (Getting ready · Ready to apply · Applying · Applied · Interview · Offer, closed behind a filter); a card opens a popup with the job's details (Application · Resume · People · Interview); Apply fills the form in a window you can see (Playwright, never submits); application cards move by their next-step button or by drag; answer bank and connections import under the board |
| 5 | Email cards: job emails, read-only | Later |
| — | StarPlace: companies you star, checked daily; their matching jobs first (★) | Mock (real with module 2) |
| — | Review agent: "I'm interested" queues a job; the agent makes it Ready in the background | Built |
| — | Discord inbox: share a job from your phone into your own channel; answered in a thread (docs/discord.md) | Built: reads your channel (you only), a thread per share; the Claude agent finds the role on the company's own board (or reads the link or text), asks when it needs to, and queues it in Applications ("From Discord"); the thread is told when it is Ready. Not yet tried against real Discord |
| — | ReachPeople: who to contact for a job, LinkedIn search links you open, a drafted note you send, saved contacts | Mock (real after module 4) |

## Sources (careerdesk/jobs/catalog.py is the one list; nothing else can be read)

| Source | What | Cost | Limits |
|---|---|---|---|
| Greenhouse, Lever, Ashby | Companies' own job boards, public APIs | Free, no key | One request per company per refresh |
| HN "Who is hiring?" | Last 3 monthly threads: companies' board links (discovery) | Free, no key | Up to 4 requests per refresh |
| Remotive | Remote software jobs | Free, no key | At most 4 fetches a day (their rule); credit Remotive, link to its job page |
| Adzuna | Broad US search (off until you add a key) | Free key, no card | 8 searches per refresh; credit Adzuna |

Not a job source, but the one other host CareerDesk talks to: **Discord** (discord.com, careerdesk/discord/api.py),
as its own bot, only your channel, only your messages. Free.

Not used: SerpAPI (Google is suing it over scraping), The Muse (refuses automated requests), LinkedIn,
Glassdoor, Levels.fyi, Blind (terms forbid automated reading), Workday and companies' own careers sites
(no public API). **Nothing CareerDesk does costs money today.** Any source that would is listed here first.

## H-1B data (careerdesk/jobs/h1b.py)

From the Department of Labor's LCA disclosure file: each employer's certified H-1B filings for computer
occupations (SOC 15-xxxx) and their median yearly wage. dol.gov refuses automated downloads, so:

1. In your browser, open dol.gov/agencies/eta/foreign-labor/performance and download the latest
   "LCA Programs (H-1B, H-1B1, E-3)" disclosure file (.xlsx; large).
2. Import it: `.venv/bin/python -m careerdesk.jobs.h1b ~/Downloads/LCA_Disclosure_Data_FY2026_Q4.xlsx`
3. Repeat each quarter. Until a file is imported, H-1B has no effect on the list.

Effect: cards show filings and the median wage; company weight +15 (10+ filings), +5 (1 to 9),
-15 (none on record). USCIS's H-1B Employer Data Hub isn't used: it went offline in March 2026 and
lacks fiscal years 2024 to 2026.

## A bounded refresh (careerdesk/jobs/guard.py)

- One refresh at a time, and not within 2 minutes of the last.
- A fixed request budget per refresh (companies + about 165); past it, every request fails at once.
- No recursion: discovery adds companies; reading a company's board never discovers more.
- At most 25 company names tried per refresh, and 300 discovered companies read (newest first).
- A discovered board that's gone (404) is retired: never read or rediscovered again.

## A short, clean job list

- One card per job: the same job ID on a job system is one job; otherwise the same company,
  a similar title and the same location. Sources are merged ("Seen on"); reposts keep their
  first-seen date; applied and skipped jobs never return as new.
- Shown: fit 60 or more, at most 10 new a day ("Show more" for the rest), one card per company
  per kind of role ("+N similar"), closed postings removed. "Not interested" asks why; the reason
  hides the job or the company. Hidden jobs keep their reason in the Hidden tab.

## Pay and company signals

| On the card | Source |
|---|---|
| Pay range | The posting (California requires one) |
| H-1B wages filed for the role | Department of Labor disclosure data |
| Layoff warning | California WARN notices |
| Levels.fyi, Glassdoor, Blind | Links you open yourself; their terms forbid automated reading |

ReachPeople never searches, scrapes or messages on LinkedIn (its terms forbid it). It builds links to
LinkedIn's own people search, which you open signed in as you, and drafts notes you send yourself.

## Decisions

| | Decision | Choice |
|---|---|---|
| D1 | Job sources | Greenhouse, Lever and Ashby public APIs; one job search API; Department of Labor H-1B data. No LinkedIn scraping (its terms forbid it) |
| D2 | Apply mode | You approve each one, reviewed in a daily batch. Apply opens the application in a visible browser window, fills every field it knows and uploads your files, and stops before Submit: you press Submit. Other sites fall back to: open the page, files downloaded, answers to copy, then Mark as applied |
| D3 | Models | Open models on Nebius (none called yet: mock outputs) |
| D4 | Where it runs | Your computer only (127.0.0.1) |
| D5 | Storage | SQLite (from module 4); the profile is a JSON file |
| D6 | Repo | Your own git repository. The code is shareable; your data (data/private/, storage/, .env) never leaves your computer |
| D7 | Email | Later: Gmail API, read-only, one label, read by a model with no tools |
| D13 | Discovery sources | Adzuna's official API (your free key; its terms allow personal job search: attribution shown, no contacting advertisers, data deleted if you stop), HN "Who is hiring?" through hn.algolia.com, and automatic discovery of each company's own board. Not SerpAPI: Google is suing it over scraping |
| D14 | Company weight | Hiring momentum, AI focus and HN presence now; H-1B filings and WARN notices next. Order: stars first, then 70% fit and 30% company |
| D15 | Review queue | SQLite (survives restarts); a job is queued once |
| D16 | Review agent | One background worker in the app, one job at a time, at most 3 tries per job, timeouts on every step |
| D17 | "Ready" means | Still open (job board API), tailored one-page resume, the form's open questions read ahead (no typing), your connections there |
| D18 | Agent is code, not a model | Free; a model only later, with approval |
| D19 | Connections | LinkedIn's own export (Connections.csv) imported by you; matched by company; stored only on your computer |
| D20 | Interview prep | Code now (topics from the posting, your stories, a plan, links to feedback sites you open); recruiter emails and mock interviews need a model |
| D21 | Claude model | claude-sonnet-5-5 by default ($2 / $10 per million tokens in / out); claude-opus-5-5 by setting |
| D22 | What Claude does | Resume chat, the resume writer (D27, D29), the Discord agent (D26) and referral drafts (D30). Claude works through tools; code checks what it can (claude/truth.py) and you confirm what only you can |
| D23 | Spending | Hard: prepaid Anthropic credits, auto-reload off. Soft: CAREERDESK_CLAUDE_MONTHLY_CAP ($5), checked before every call; spending shown on screen |
| D24 | What Claude sees | Your profile and your request only; never the answer bank, self-identification or connections |
| D25 | Phone inbox | Discord: a bot in your private server's #careerdesk; the laptop checks it every 20 s over HTTPS (no hosting, no open port, no discord.py); only DISCORD_OWNER_ID is read; one thread per share; read position saved, so shares sent while the laptop sleeps are read when it wakes |
| D26 | Discord agent | Claude chooses through 3 tools (find_roles, read_post, queue: discord/tools.py); code does every action; queue takes only ids code gave in that thread; Claude sees the thread and tool results only, never your profile; several matches: listed and you pick (unless "all"); a role that breaks a rule is marked and queued only on your yes; at most 5 queued per message; at most 4 tool rounds per message; a LinkedIn link is never fetched |
| D28 | Screenshots in Discord | Images you attach (PNG, JPEG, WebP, GIF, up to 3.75 MB, 3 per message) are fetched from Discord's file servers only, kept in storage/discord/, and shown to Claude with your last 3 messages, so it reads the company and title and searches their board. About $0.005 more per image |
| D27 | Resume writer | Its job: make your resume fit the open position. Your resume is the base data; Claude rewrites the summary and lines freely in the posting's language, brings out what your facts already show, and adds experience the role asks for (D29). Code chooses the starting lines, keeps it to one page, and shows before → after for every change |
| D29 | Experience Claude adds | Claude may add lines or skills the posting asks for that your resume doesn't show (e.g. the role is on an A/B testing team: "Ran A/B tests on checkout"), and asks about missing parts ("Have you worked on A/B testing? Where?"). Each addition is marked **to confirm** on the resume and in the job's popup: ✓ True (saved to your profile as a fact, so every later resume can use it; you may correct the wording) or ✗ Not me (removed). A resume with an addition still to confirm can't be applied with or downloaded as final. Lines Claude only rewords are checked by truth.py as before |
| D31 | Profile resumes | Your profile is the pool of facts about you (the cards). From it, one resume per title (Frontend, Full Stack, Product, AI Engineer, or your own title) is generated, saved in data/private/resumes/, and previewed and downloaded on the Profile page. When the pool changes, the affected ones say "new facts: rebuild"; nothing changes silently |
| D32 | Applications use them | A job takes the profile resume for its title ("Product" in the title → Product Engineer, else its track); you can switch. If it already covers what the posting asks (code's check, free), it is used as it is; if not, Claude customizes a copy for that job only (additions to confirm, D29). None generated yet for that title: the review agent makes it from the pool and says so. Confirmed additions go into the pool |
| D33 | Board order | Jobs you asked for in Discord ("From Discord request") and jobs at companies you starred in StarPlace ("★ StarPlace") come first in each board column; each group, and the rest, keep the order you added them |
| D34 | Resume file names | Every resume file is named "<Your_Name>_Resume.pdf" (what recruiters see: no company in it). Each application keeps its copy in storage/applications/<Company> - <Role>/ (a second application to the same role gets " (2)"). Rules: resume/rules.py file_name, folder_name |
| D35 | Applications board | Review and Tracker became one board (web/js/board.js): cards in columns, a popup per job (job-popup.js, job-details.js). The first two columns are the review agent's (a job gets there when it is prepared); cards you applied to move between Applying, Applied, Interview, Offer and Closed by button or drag. Submitting takes the job out of the review queue |
| D30 | Referral drafts | Claude drafts, you send (CareerDesk never posts on LinkedIn): warm and brief; a connection note of 300 characters or fewer and a message of about 80 to 120 words; 1 or 2 pointers on your relevant experience for that role, from your confirmed facts; a link to one of your apps when it fits the role (from your profile's projects) |
| D8 | Company discovery | A watchlist fed by HN "Who is hiring?", the YC directory, funding-news RSS and you; careers pages checked daily; a paste-a-URL box |

## Security

- Only listed sources are read. A careers page or pasted link is fetched over HTTPS only, with a
  size cap and a timeout. Claude reads posts and messages as data: in the Discord agent it can only ask for
  three tools (search allowed boards, read an allowed link, queue a job it found), and code does each one.
- Page and email text is shown as text, never HTML.
- Nothing is sent without your click.
- Your profile and applications stay in `data/private/` and `storage/`, both in .gitignore; `.env` is
  readable by your user account only.
- The app answers only requests addressed to 127.0.0.1 or localhost (DNS rebinding); a request that changes
  something is refused when the browser says it came from another website, and no page can be framed by
  another site (careerdesk/security.py). Files CareerDesk writes are readable by your account only.
  Job board fetches follow a redirect only to another allowed host; Discord requests never follow one, so the
  bot token goes to discord.com only. Job links are kept and shown only when they are https.
- Claude calls go one at a time, priced at their most before the call, never retried on their own: the
  monthly cap holds. Prepaid credits with auto-reload off are the hard limit.
- Every browser window CareerDesk opens has no logins, no service workers, and LinkedIn blocked by host
  (pages, scripts, images, WebSockets): apply/browser.py fresh_context.
- Discord: a private bot in a private channel, only your user id is read, 6 permissions; details in docs/discord.md.
