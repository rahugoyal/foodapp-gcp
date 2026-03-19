# Global connection store
# Separate file to avoid circular imports

# Unicast: user_id → connections (existing)
active_connections = {}

# Broadcast: all connected websockets (new!)
broadcast_connections = []
