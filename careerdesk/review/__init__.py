"""The review agent and the Applications window: Up next fills itself (window.py); on Proceed, the agent gets the
job ready in the background.

    queue.py        the queue in SQLite: queued, preparing, ready, closed, attention
    agent.py        the worker: still open? tailored resume, the form's open questions, people you know
    connections.py  your LinkedIn connections, from LinkedIn's own export (Connections.csv)
    routes.py       /api/review, /api/connections
"""
