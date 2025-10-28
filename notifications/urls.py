from django.urls import path

from notifications.views import NotificationViewSet

urlpatterns = [
    path("", NotificationViewSet.as_view({"get": "list"}), name="notification-list"),
    path(
        "<int:pk>/",
        NotificationViewSet.as_view({"get": "retrieve"}),
        name="notification-detail",
    ),
    path(
        "<int:pk>/mark-read/",
        NotificationViewSet.as_view({"patch": "mark_read"}),
        name="notification-mark-read",
    ),
    path(
        "mark-all-read/",
        NotificationViewSet.as_view({"patch": "mark_all_read"}),
        name="notification-mark-all-read",
    ),
    path(
        "clear-all/",
        NotificationViewSet.as_view({"delete": "clear_all"}),
        name="notification-clear-all",
    ),
]
