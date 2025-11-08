from django.urls import path

from profiles.views import (
    BlockedUserDetailView,
    BlockedUserListCreateView,
    ProfileGalleryItemView,
    ProfileGalleryView,
    ProfileVerificationRequestView,
    UserLocationAPIView,
    UserPreferencesAPIView,
    UserProfileViewSet,
)
from profiles.views_theme import list_themes, user_theme

urlpatterns = [
    # Theme endpoints
    path("themes/", list_themes, name="theme-list"),
    path("themes/me/", user_theme, name="user-theme"),
    path(
        "blocked-users/",
        BlockedUserListCreateView.as_view(),
        name="blocked-user-list",
    ),
    path(
        "location/",
        UserLocationAPIView.as_view(),
        name="profile-location",
    ),
    path(
        "blocked-users/<int:user_id>/",
        BlockedUserDetailView.as_view(),
        name="blocked-user-detail",
    ),
    path(
        "",
        UserProfileViewSet.as_view({"get": "list", "post": "create"}),
        name="profile-list",
    ),
    path(
        "<int:pk>/",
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
        "me/",
        UserProfileViewSet.as_view({"get": "me", "patch": "me"}),
        name="profile-me",
    ),
    path(
        "discover/",
        UserProfileViewSet.as_view({"get": "discover"}),
        name="profile-discover",
    ),
    path(
        "<int:user_id>/view/",
        UserProfileViewSet.as_view({"post": "view"}),
        name="profile-view",
    ),
    path(
        "viewers/",
        UserProfileViewSet.as_view({"get": "viewers"}),
        name="profile-viewers",
    ),
    path(
        "stats/",
        UserProfileViewSet.as_view({"get": "stats"}),
        name="profile-stats",
    ),
    path("preferences/", UserPreferencesAPIView.as_view(), name="preferences"),
    path(
        "verification/request/",
        ProfileVerificationRequestView.as_view(),
        name="profile-verification-request",
    ),
    path("gallery/", ProfileGalleryView.as_view(), name="profile-gallery"),
    path(
        "gallery/<int:photo_id>/",
        ProfileGalleryItemView.as_view(),
        name="profile-gallery-detail",
    ),
]
