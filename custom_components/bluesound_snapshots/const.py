"""Constants for the Snapshots Server for Bluesound integration."""

DOMAIN = "bluesound_snapshots"
NAME = "Snapshots Server for Bluesound"
CONF_URL = "url"

# Fallback poll; live updates come from /api/state/stream.
POLL_SECONDS = 300
RECALL_STATES = ["idle", "running", "done", "failed"]
