"""Legacy import wrapper for serializers.

The project has been modularised into dedicated Django apps (authentication,
profiles, matchmaking, messaging, notifications, premium). To preserve backwards
compatibility with existing imports that reference ``accounts.serializers``,
this module now re-exports serializer classes from the new apps.
"""

from authentication.serializers import (
    AccountDeleteSerializer,
    ChangePasswordSerializer,
    EmailVerificationSerializer,
    LoginSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetSerializer,
    UserRegistrationSerializer,
)
from messaging.serializers import MessageSerializer, SendMessageSerializer
from matchmaking.serializers import (
    FavoriteCreateSerializer,
    FavoriteSerializer,
    LikeSerializer,
    MatchSerializer,
)
from notifications.serializers import NotificationSerializer
from premium.serializers import (
    PremiumSubscriptionSerializer,
    PremiumTierSerializer,
    SubscriptionCreateSerializer,
)
from profiles.serializers import (
    BasicUserSerializer,
    DiscoverySerializer,
    ProfileBoostSerializer,
    ProfileViewersSerializer,
    UserPreferencesSerializer,
    UserProfileSerializer,
    UserProfileUpdateSerializer,
)

__all__ = [
    "AccountDeleteSerializer",
    "ChangePasswordSerializer",
    "EmailVerificationSerializer",
    "LoginSerializer",
    "PasswordResetConfirmSerializer",
    "PasswordResetSerializer",
    "UserRegistrationSerializer",
    "MessageSerializer",
    "SendMessageSerializer",
    "FavoriteCreateSerializer",
    "FavoriteSerializer",
    "LikeSerializer",
    "MatchSerializer",
    "NotificationSerializer",
    "PremiumSubscriptionSerializer",
    "PremiumTierSerializer",
    "SubscriptionCreateSerializer",
    "BasicUserSerializer",
    "DiscoverySerializer",
    "ProfileBoostSerializer",
    "ProfileViewersSerializer",
    "UserPreferencesSerializer",
    "UserProfileSerializer",
    "UserProfileUpdateSerializer",
]
