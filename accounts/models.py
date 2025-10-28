"""Compatibility layer for legacy imports.

All model definitions now live in feature-focused Django apps. This module
re-exports those models so existing imports that still reference
``accounts.models`` continue to function.
"""

from authentication.models import EmailVerification
from matchmaking.models import Favorite, Like, Match, SwipeHistory, UserPreferences
from messaging.models import Message
from notifications.models import Notification
from premium.models import AppSettings
from profiles.models import (
    BlockedUser,
    Interest,
    Photo,
    ProfileBoost,
    Report,
    UserInterest,
    UserLocation,
    UserProfile,
    UserProfileViewers,
    basic_information_choices,
    university_choices,
)

__all__ = [
    "EmailVerification",
    "Favorite",
    "Like",
    "Match",
    "SwipeHistory",
    "UserPreferences",
    "Message",
    "Notification",
    "AppSettings",
    "BlockedUser",
    "Interest",
    "Photo",
    "ProfileBoost",
    "Report",
    "UserInterest",
    "UserLocation",
    "UserProfile",
    "UserProfileViewers",
    "basic_information_choices",
    "university_choices",
]
