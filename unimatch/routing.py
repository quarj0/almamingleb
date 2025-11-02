from messaging.routing import websocket_urlpatterns as messaging_websocket_patterns
from notifications.routing import websocket_urlpatterns as notification_websocket_patterns

websocket_urlpatterns = [
    *messaging_websocket_patterns,
    *notification_websocket_patterns,
]
