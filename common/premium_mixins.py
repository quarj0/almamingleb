from rest_framework.exceptions import PermissionDenied
from common.premium import PremiumFeatures


class PremiumFeatureRequiredMixin:
    """Mixin to require specific premium feature for view access"""

    required_feature = None  # Must be set by the view

    def check_permissions(self, request):
        super().check_permissions(request)
        if not self.required_feature:
            raise ValueError("required_feature must be set on the view")

        if not PremiumFeatures.can_use_feature(request.user, self.required_feature):
            raise PermissionDenied(
                "This feature requires an active premium subscription"
            )


class UnlimitedSwipesMixin(PremiumFeatureRequiredMixin):
    """Require unlimited swipes feature"""

    required_feature = "unlimited_swipes"


class SeeLikesMixin(PremiumFeatureRequiredMixin):
    """Require see likes feature"""

    required_feature = "see_likes"


class AdvancedFiltersMixin(PremiumFeatureRequiredMixin):
    """Require advanced filters feature"""

    required_feature = "advanced_filters"


class PriorityMatchingMixin(PremiumFeatureRequiredMixin):
    """Require priority matching feature"""

    required_feature = "priority_matching"


class ReadReceiptsMixin(PremiumFeatureRequiredMixin):
    """Require read receipts feature"""

    required_feature = "read_receipts"


class ProfileThemesMixin(PremiumFeatureRequiredMixin):
    """Require profile themes feature"""

    required_feature = "profile_themes"


class IncognitoModeMixin(PremiumFeatureRequiredMixin):
    """Require incognito mode feature"""

    required_feature = "incognito_mode"
