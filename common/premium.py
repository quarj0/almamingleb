from typing import Optional
from django.contrib.auth.models import User
from django.utils import timezone
from payment.models import PremiumSubscription, PremiumTier


class PremiumFeatures:
    """Service class to check and manage premium features"""

    @staticmethod
    def get_user_subscription(user: User) -> Optional[PremiumSubscription]:
        """Get user's current active subscription"""
        try:
            subscription = user.premium_subscription
            if subscription and subscription.is_active:
                return subscription
        except PremiumSubscription.DoesNotExist:
            pass
        return None

    @staticmethod
    def get_user_tier(user: User) -> Optional[PremiumTier]:
        """Get user's current premium tier"""
        subscription = PremiumFeatures.get_user_subscription(user)
        return subscription.tier if subscription else None

    @staticmethod
    def can_use_feature(user: User, feature: str) -> bool:
        """Check if user can use a specific premium feature"""
        subscription = PremiumFeatures.get_user_subscription(user)
        if not subscription:
            return False

        tier_features = subscription.tier.features
        return tier_features.get(feature, False)

    @staticmethod
    def get_monthly_boosts(user: User) -> int:
        """Get number of monthly boosts available to user"""
        subscription = PremiumFeatures.get_user_subscription(user)
        if not subscription:
            return 0

        tier_features = subscription.tier.features
        return tier_features.get("monthly_boosts", 0)

    @staticmethod
    def has_unlimited_swipes(user: User) -> bool:
        """Check if user has unlimited swipes"""
        return PremiumFeatures.can_use_feature(user, "unlimited_swipes")

    @staticmethod
    def can_see_likes(user: User) -> bool:
        """Check if user can see who liked them"""
        return PremiumFeatures.can_use_feature(user, "see_likes")

    @staticmethod
    def has_advanced_filters(user: User) -> bool:
        """Check if user has access to advanced filters"""
        return PremiumFeatures.can_use_feature(user, "advanced_filters")

    @staticmethod
    def has_priority_matching(user: User) -> bool:
        """Check if user has priority in matching algorithm"""
        return PremiumFeatures.can_use_feature(user, "priority_matching")

    @staticmethod
    def has_read_receipts(user: User) -> bool:
        """Check if user has access to read receipts"""
        return PremiumFeatures.can_use_feature(user, "read_receipts")

    @staticmethod
    def has_profile_themes(user: User) -> bool:
        """Check if user has access to profile themes"""
        return PremiumFeatures.can_use_feature(user, "profile_themes")

    @staticmethod
    def has_incognito_mode(user: User) -> bool:
        """Check if user has access to incognito mode"""
        return PremiumFeatures.can_use_feature(user, "incognito_mode")
