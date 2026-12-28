from django.urls import include, path
from django.contrib import admin

from profiles.views import UserPreferencesAPIView


urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("rest_framework.urls", namespace="rest_framework")),
    # Core API namespaces
    path("auth/", include("authentication.urls")),
    path("profile/", include("profiles.urls")),
    path("payment/", include("payment.urls")),
    # Account-prefixed namespaces (backwards compatibility)
    path("account/", include("matchmaking.urls")),
    path("account/auth/", include("authentication.urls")),
    path("account/profile/", include("profiles.urls")),
    path("account/profiles/", include("profiles.urls")),
    path("account/messages/", include("messaging.urls")),
    path("premium/", include("premium.urls")),
    path("account/notifications/", include("notifications.urls")),
    path(
        "account/preferences/",
        UserPreferencesAPIView.as_view(),
        name="account-preferences",
    ),
    # Campus features
    path("campus/", include("campus.urls")),
    path("api/room/", include("room.urls")),
]
