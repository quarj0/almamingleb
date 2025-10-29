from django.urls import path, include
from rest_framework.routers import DefaultRouter

from matchmaking.views import FavoriteViewSet, MatchViewSet, SwipeAPIView
from matchmaking.views_advanced import AdvancedFilterViewSet

# Create a router for viewsets
router = DefaultRouter()
router.register(r"filters", AdvancedFilterViewSet, basename="filter")

urlpatterns = [
    path("swipe/like/", SwipeAPIView.as_view(), {"action": "like"}, name="swipe-like"),
    path(
        "swipe/super-like/",
        SwipeAPIView.as_view(),
        {"action": "super-like"},
        name="swipe-super-like",
    ),
    path("swipe/pass/", SwipeAPIView.as_view(), {"action": "pass"}, name="swipe-pass"),
    path(
        "matches/",
        MatchViewSet.as_view({"get": "list"}),
        name="match-list",
    ),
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
    # Include advanced filter URLs
    path("", include(router.urls)),
]
