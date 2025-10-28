from django.urls import include, path

from profiles.views import UserPreferencesAPIView

urlpatterns = [
    path("auth/", include("authentication.urls")),
    path("profiles/", include("profiles.urls")),
    path("profile/", include("profiles.urls")),
    path("messages/", include("messaging.urls")),
    path("premium/", include("premium.urls")),
    path("notifications/", include("notifications.urls")),
    # Backwards compatible preferences endpoint
    path("preferences/", UserPreferencesAPIView.as_view(), name="preferences"),
    path("", include("matchmaking.urls")),
]
