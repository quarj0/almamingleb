from messaging.routing import websocket_urlpatterns as messaging_websocket_patterns

# Notifications are delivered via Supabase Realtime. Only chat uses Channels.
websocket_urlpatterns = [
    *messaging_websocket_patterns,
]
