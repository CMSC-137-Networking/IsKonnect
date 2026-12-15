"""Server limits and timeouts."""

# Connection and storage limits
MAX_CLIENTS = 200        
HISTORY_LIMIT = 50      # messages per room 
OUTBOX_SIZE = 256       # queued frames per client

# Timeouts (seconds)
LOGIN_TIMEOUT = 30.0     
FLUSH_TIMEOUT = 2.0     


# Heartbeat (seconds)
PING_INTERVAL = 20.0     
IDLE_TIMEOUT = 60.0      

# Rate limiting: 10 messages per 5 seconds
RATE_WINDOW = 5.0        
RATE_MAX = 10            
