"""CareerDesk: a job-search companion. See app.py for the routes and docs/PLAN.md for the plan."""

# Trust the computer's own certificate list for HTTPS. Python from python.org ships
# without one, so without this every job board request fails its certificate check.
import truststore

truststore.inject_into_ssl()
