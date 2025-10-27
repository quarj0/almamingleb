from django.urls import path
from .views import (
    AuthenticationAPIView,
    LogoutView,
    UserProfileViewSet,
    SwipeAPIView,
    MatchViewSet,
    MessageViewSet,
    PremiumAPIView,
    FavoriteViewSet,
    UserPreferencesAPIView,
    NotificationViewSet,
)

urlpatterns = [
    # Authentication API endpoints
    path(
        "auth/register/",
        AuthenticationAPIView.as_view(),
        {"action": "register"},
        name="auth-register",
    ),
    path(
        "auth/login/",
        AuthenticationAPIView.as_view(),
        {"action": "login"},
        name="auth-login",
    ),
    path(
        "auth/verify/email/",
        AuthenticationAPIView.as_view(),
        {"action": "verify-email"},
        name="auth-verify-email",
    ),
    path(
        "auth/resend-otp/",
        AuthenticationAPIView.as_view(),
        {"action": "resend-otp"},
        name="auth-resend-otp",
    ),
    path(
        "auth/refresh-token/",
        AuthenticationAPIView.as_view(),
        {"action": "refresh-token"},
        name="auth-refresh-token",
    ),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path(
        "auth/reset-password/",
        AuthenticationAPIView.as_view(),
        {"action": "reset_password"},
        name="auth-reset-password",
    ),
    path(
        "auth/change-password/",
        AuthenticationAPIView.as_view(),
        {"action": "change_password"},
        name="auth-change-password",
    ),
    path(
        "auth/delete-account/",
        AuthenticationAPIView.as_view(),
        {"action": "delete"},
        name="auth-delete-account",
    ),
    # User Profile endpoints
    path(
        "profiles/",
        UserProfileViewSet.as_view({"get": "list", "post": "create"}),
        name="profile-list",
    ),
    path(
        "profiles/<int:pk>/",
        UserProfileViewSet.as_view(
            {
                "get": "retrieve",
                "put": "update",
                "patch": "partial_update",
                "delete": "destroy",
            }
        ),
        name="profile-detail",
    ),
    path(
        "profiles/me/",
        UserProfileViewSet.as_view({"get": "me", "patch": "me"}),
        name="profile-me",
    ),
    path(
        "profiles/discover/",
        UserProfileViewSet.as_view({"get": "discover"}),
        name="profile-discover",
    ),
    path(
        "profiles/<int:user_id>/view/",
        UserProfileViewSet.as_view({"post": "view"}),
        name="profile-view",
    ),
    path(
        "profiles/viewers/",
        UserProfileViewSet.as_view({"get": "viewers"}),
        name="profile-viewers",
    ),
    path(
        "profiles/stats/",
        UserProfileViewSet.as_view({"get": "stats"}),
        name="profile-stats",
    ),
    # Swipe API endpoints
    path("swipe/like/", SwipeAPIView.as_view(), {"action": "like"}, name="swipe-like"),
    path(
        "swipe/super-like/",
        SwipeAPIView.as_view(),
        {"action": "super-like"},
        name="swipe-super-like",
    ),
    path("swipe/pass/", SwipeAPIView.as_view(), {"action": "pass"}, name="swipe-pass"),
    # Match endpoints
    path("matches/", MatchViewSet.as_view({"get": "list"}), name="match-list"),
    path(
        "matches/<int:pk>/",
        MatchViewSet.as_view({"get": "retrieve"}),
        name="match-detail",
    ),
    path(
        "matches/<int:pk>/unmatch/",
        MatchViewSet.as_view({"delete": "unmatch"}),
        name="match-unmatch",
    ),
    path(
        "matches/conversations/",
        MatchViewSet.as_view({"get": "conversations"}),
        name="match-conversations",
    ),
    # Message endpoints
    path(
        "messages/",
        MessageViewSet.as_view({"get": "list", "post": "create"}),
        name="message-list",
    ),
    path(
        "messages/<int:pk>/",
        MessageViewSet.as_view(
            {
                "get": "retrieve",
                "put": "update",
                "patch": "partial_update",
                "delete": "destroy",
            }
        ),
        name="message-detail",
    ),
    path(
        "messages/conversation/",
        MessageViewSet.as_view({"get": "conversation"}),
        name="message-conversation",
    ),
    # Premium API endpoints
    path("premium/", PremiumAPIView.as_view(), name="premium-get"),
    path(
        "premium/subscribe/",
        PremiumAPIView.as_view(),
        {"action": "subscribe"},
        name="premium-subscribe",
    ),
    path(
        "premium/cancel/",
        PremiumAPIView.as_view(),
        {"action": "cancel"},
        name="premium-cancel",
    ),
    path(
        "premium/boost/",
        PremiumAPIView.as_view(),
        {"action": "boost"},
        name="premium-boost",
    ),
    # Favorite endpoints
    path(
        "favorites/",
        FavoriteViewSet.as_view({"get": "list", "post": "create"}),
        name="favorite-list",
    ),
    path(
        "favorites/<int:pk>/",
        FavoriteViewSet.as_view({"get": "retrieve", "delete": "destroy"}),
        name="favorite-detail",
    ),
    # User Preferences endpoint
    path("preferences/", UserPreferencesAPIView.as_view(), name="preferences"),
    # Notification endpoints
    path(
        "notifications/",
        NotificationViewSet.as_view({"get": "list"}),
        name="notification-list",
    ),
    path(
        "notifications/<int:pk>/",
        NotificationViewSet.as_view({"get": "retrieve"}),
        name="notification-detail",
    ),
    path(
        "notifications/<int:pk>/mark_read/",
        NotificationViewSet.as_view({"patch": "mark_read"}),
        name="notification-mark-read",
    ),
    path(
        "notifications/mark_all_read/",
        NotificationViewSet.as_view({"patch": "mark_all_read"}),
        name="notification-mark-all-read",
    ),
    path(
        "notifications/clear_all/",
        NotificationViewSet.as_view({"delete": "clear_all"}),
        name="notification-clear-all",
    ),
]
