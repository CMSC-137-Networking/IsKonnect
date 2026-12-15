"""Server limits and timeouts."""

# All numeric limits for the server live here, in one place, so they are easy to
# find and change. Other modules read them as config.NAME at the moment they need them.
# Units: 'seconds' means seconds of real time; 'per room' etc. are described beside each one.
MAX_CLIENTS = 200        # connections allowed at once
HISTORY_LIMIT = 50       # messages remembered per room
OUTBOX_SIZE = 256        # frames queued per client before it is dropped
LOGIN_TIMEOUT = 30.0     # seconds a new connection has to log in
FLUSH_TIMEOUT = 2.0      # seconds to deliver queued frames when closing
PING_INTERVAL = 20.0     # seconds between heartbeat pings
IDLE_TIMEOUT = 60.0      # drop a logged-in client silent for this long
RATE_WINDOW = 5.0        # flood control: at most RATE_MAX chats ...
RATE_MAX = 10            # ... per RATE_WINDOW seconds, per user
