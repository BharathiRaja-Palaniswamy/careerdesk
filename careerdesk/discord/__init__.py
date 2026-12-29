"""Discord: share a job from your phone into your own #careerdesk channel; CareerDesk answers there.

    api.py     the only file that talks to Discord (discord.com, as CareerDesk's bot, never as you)
    store.py   what has been read, the threads (one per job you share) and their conversations
    inbox.py   the background reader: your messages only, a thread per share, an answer for each
    agent.py   the answer: Claude reads the thread and chooses tools; code runs them (tools.py)
    tools.py   find_roles (find.py), read_post, queue: the only things Claude can ask for
    session.py one message being answered: what its tools share
    matches.py the roles found in each thread, by id: the only jobs `queue` accepts
    ready.py   "Ready" news in the thread when the review agent finishes a job you queued
Off until DISCORD_BOT_TOKEN, DISCORD_CHANNEL_ID and DISCORD_OWNER_ID are in .env (docs/discord.md).
Nothing here opens LinkedIn: a LinkedIn link you share is only text in a message.
"""
