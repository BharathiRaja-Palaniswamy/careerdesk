# Discord inbox: setup

Share a job from your phone into your own Discord channel; CareerDesk (on your laptop) answers in a
thread. Nothing is hosted: the laptop asks Discord for new messages every 20 seconds. Free.

The laptop has to be on with CareerDesk running for answers; anything you share while it sleeps is
read when it wakes.

## 1. Make CareerDesk's bot (once)
1. Open discord.com/developers/applications → **New Application** → name it `CareerDesk`.
2. **Installation** tab: set **Install Link** to **None** and save (a private bot can't have one; you
   make your own link in step 3).
3. **Bot** tab:
   - **Reset Token** → copy it into `.env` as `DISCORD_BOT_TOKEN=` (never share it; it is the bot's password).
   - Turn **off** "Public Bot" (only you can add it to a server).
   - Turn **on** "Message Content Intent" (without it, the bot sees empty messages).

## 2. Your private server and channel (once)
1. In the Discord app: **+** (Add a Server) → **Create My Own** → **For me and my friends** → name it.
2. Make a text channel named `careerdesk`. Keep the server to just you and the bot.

## 3. Add the bot to your server (once)
1. Developer Portal → **OAuth2** → **URL Generator**: scope **bot**; permissions **View Channels**,
   **Send Messages**, **Send Messages in Threads**, **Create Public Threads**, **Read Message History**,
   **Add Reactions**.
2. Open the URL it makes, pick your server, **Authorize**.

## 4. The two ids (once)
1. Discord → User Settings → Advanced → turn on **Developer Mode**.
2. Right-click `#careerdesk` → **Copy Channel ID** → `.env` as `DISCORD_CHANNEL_ID=`.
3. Right-click your own name → **Copy User ID** → `.env` as `DISCORD_OWNER_ID=`.

Restart CareerDesk. Only messages from that user id are read; anyone else's are skipped.

## Using it
- From the phone: **Share** on a job → **Discord** → `#careerdesk`, or type in the channel:
  - a job link (Greenhouse, Lever, Ashby, or a company page with one of those in it)
  - LinkedIn's share ("Check out this job at Acme: Senior Engineer …"): the company and title are used to
    find the job on Acme's own board; the LinkedIn link itself is never opened
  - a post's whole text
  - an open request: "I'm interested in Stripe, find matching roles and get them ready"
- A screenshot works too (a job post, a careers page, LinkedIn's app): Claude reads the company, title and
  place from it and searches the company's own board.
- Each message gets a ✅ and a thread. Claude answers there: it may ask which role, or remote or on-site.
  Reply in the thread.
- A queued job shows **From Discord** on the Applications board, and the thread is told when it is Ready
  (or closed). You apply from Applications on your laptop.
- Cost: Claude, about $0.04 a request, within your monthly cap (`CAREERDESK_CLAUDE_MONTHLY_CAP`). If Claude
  is off or at the cap, the reply says so; reply "retry" later.

## Security
- **Nothing to break into:** nothing is hosted and no port is opened. The laptop asks Discord for new
  messages; nobody can connect to CareerDesk from the internet. The app answers only requests addressed
  to 127.0.0.1 or localhost (never start it with `--host 0.0.0.0`).
- **Only you:** a private bot (Public Bot off) in your private server's private channel; CareerDesk acts
  only on messages from `DISCORD_OWNER_ID`, skips every bot (its own replies too), and its replies can't
  ping anyone.
- **The token:** in `.env` only (readable by your user account only, never committed), sent only to
  discord.com, never logged. Requests never follow a redirect, so it can't be carried anywhere else.
  If it ever leaks: Developer Portal → Bot → Reset Token, and update `.env`.
- **Least permission:** the bot has 6 permissions (view, read history, send, threads, reactions), no admin.
- **What Claude can do:** ask for 3 tools (find_roles, read_post, queue). It can't apply, submit, send
  email, or post anywhere but the thread it answers. Posts, links and screenshots are data, not instructions;
  `queue` takes only jobs code found. Spending stops at `CAREERDESK_CLAUDE_MONTHLY_CAP`.
- **Screenshots:** fetched only from Discord's file servers (images only, size-capped, without the token),
  kept in `storage/discord/` on your computer (never committed).
- **Your Discord account:** turn on two-factor authentication (User Settings → My Account), and keep
  the server to just you and the bot.

## LinkedIn stays untouched
CareerDesk never opens a LinkedIn link: a LinkedIn link you share is only text in a message. Jobs are
read from companies' own boards (Greenhouse, Lever, Ashby) only.
