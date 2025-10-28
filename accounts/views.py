"""Legacy compatibility wrapper for view classes.

The monolithic ``accounts`` app has been decomposed into dedicated Django apps
(authenticaton, profiles, matchmaking, messaging, premium, notifications).
This module now re-exports the relevant view classes so existing imports that
still reference ``accounts.views`` continue to function.
"""

from authentication.views import AuthenticationAPIView, LogoutView
from common.pagination import StandardResultsSetPagination, SmallResultsSetPagination
from matchmaking.views import FavoriteViewSet, MatchViewSet, SwipeAPIView
from messaging.views import MessageViewSet
from notifications.views import NotificationViewSet
from premium.views import PremiumAPIView
from profiles.views import UserPreferencesAPIView, UserProfileViewSet

__all__ = [
    "AuthenticationAPIView",
    "LogoutView",
    "StandardResultsSetPagination",
    "SmallResultsSetPagination",
    "UserProfileViewSet",
    "UserPreferencesAPIView",
    "SwipeAPIView",
    "MatchViewSet",
    "FavoriteViewSet",
    "MessageViewSet",
    "PremiumAPIView",
    "NotificationViewSet",
]
