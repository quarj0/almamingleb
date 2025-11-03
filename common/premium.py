from typing import Any, Dict, Optional
from django.contrib.auth.models import User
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
    def _get_subscription_context(
        user: User,
    ) -> tuple[Optional[PremiumSubscription], Optional[str], Dict[str, Any]]:
        subscription = PremiumFeatures.get_user_subscription(user)
        if not subscription:
            return None, None, {}
        features = subscription.tier.features or {}
        return subscription, subscription.billing_cycle, features

    @staticmethod
    def _resolve_feature(
        features: Dict[str, Any], key: str, cycle: Optional[str], default: Any = None
    ) -> Any:
        value = features.get(key, default)

        if isinstance(value, dict):
            if cycle and cycle in value:
                return value.get(cycle, default)
            # fall back to a sensible default
            return (
                value.get("monthly")
                if "monthly" in value
                else value.get("annual", default)
            )

        return value if value is not None else default

    @staticmethod
    def get_effective_feature_map(user: User) -> Dict[str, Any]:
        subscription, cycle, features = PremiumFeatures._get_subscription_context(user)
        if not subscription:
            return {}

        def resolve(key, default=None):
            return PremiumFeatures._resolve_feature(features, key, cycle, default)

        unlimited = bool(resolve("unlimited_swipes", False))
        daily_cap = resolve("daily_swipe_cap")
        if unlimited:
            daily_cap = None

        super_likes_value = resolve("super_likes")
        if isinstance(super_likes_value, (int, float)):
            super_likes_value = int(super_likes_value)

        monthly_boosts_value = resolve("monthly_boosts")
        if isinstance(monthly_boosts_value, (int, float)):
            monthly_boosts_value = int(monthly_boosts_value)

        return {
            "tier": subscription.tier.display_name or subscription.tier.name,
            "billing_cycle": cycle,
            "see_likes": bool(resolve("see_likes")),
            "advanced_filters": bool(resolve("advanced_filters")),
            "priority_matching": bool(resolve("priority_matching")),
            "read_receipts": bool(resolve("read_receipts")),
            "profile_themes": bool(resolve("profile_themes")),
            "incognito_mode": bool(resolve("incognito_mode")),
            "unlimited_swipes": unlimited,
            "daily_swipe_cap": (
                int(daily_cap) if isinstance(daily_cap, (int, float)) else daily_cap
            ),
            "super_likes": super_likes_value,
            "monthly_boosts": monthly_boosts_value,
        }

    @staticmethod
    def can_use_feature(user: User, feature: str) -> bool:
        """Check if user can use a specific premium feature"""
        subscription, cycle, features = PremiumFeatures._get_subscription_context(user)
        if not subscription:
            return False

        value = PremiumFeatures._resolve_feature(features, feature, cycle, False)
        if isinstance(value, bool):
            return value
        if isinstance(value, (int, float)):
            return value > 0
        return bool(value)

    @staticmethod
    def get_monthly_boosts(user: User) -> int:
        """Get number of monthly boosts available to user"""
        subscription, cycle, features = PremiumFeatures._get_subscription_context(user)
        if not subscription:
            return 0

        value = PremiumFeatures._resolve_feature(features, "monthly_boosts", cycle, 0)
        if value in (None, "", False):
            return 0
        return int(value)

    @staticmethod
    def get_super_like_quota(user: User) -> Optional[int]:
        """Get number of super likes available for the current cycle"""
        subscription, cycle, features = PremiumFeatures._get_subscription_context(user)
        if not subscription:
            return 1

        value = PremiumFeatures._resolve_feature(features, "super_likes", cycle, 1)
        if value in (None, "", False):
            return None if PremiumFeatures.has_unlimited_swipes(user) else 1
        return int(value)

    @staticmethod
    def get_daily_swipe_cap(user: User) -> Optional[int]:
        """Return daily swipe cap or None for unlimited"""
        subscription, cycle, features = PremiumFeatures._get_subscription_context(user)
        if not subscription:
            return 50

        if PremiumFeatures.has_unlimited_swipes(user):
            return None

        value = PremiumFeatures._resolve_feature(features, "daily_swipe_cap", cycle, 50)
        if value in (None, "", False):
            return None
        return int(value)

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
