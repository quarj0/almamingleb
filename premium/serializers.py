from datetime import datetime
from django.utils import timezone
from rest_framework import serializers

from payment.models import (
    PremiumSubscription,
    PremiumTier,
    Payment,
    CoinPackage,
    CoinTransaction,
)

FEATURE_LABELS = {
    "unlimited_swipes": "Unlimited Swipes",
    "see_likes": "See Who Likes You",
    "advanced_filters": "Advanced Filters",
    "priority_matching": "Priority Matching",
    "read_receipts": "Read Receipts",
    "profile_themes": "Exclusive Profile Themes",
    "incognito_mode": "Incognito Mode",
    "super_likes": "Super Likes",
    "monthly_boosts": "Profile Boosts",
}


class PremiumTierSerializer(serializers.ModelSerializer):
    display_features = serializers.SerializerMethodField()

    class Meta:
        model = PremiumTier
        fields = [
            "id",
            "name",
            "display_name",
            "description",
            "monthly_price",
            "annual_price",
            "features",
            "display_features",
            "is_active",
            "paystack_monthly_plan",
            "paystack_annual_plan",
            "created_at",
            "updated_at",
        ]

    def get_display_features(self, obj):
        """
        Convert plain text features into a list and match known labels.
        Example admin input:
            unlimited_swipes
            see_likes
            read_receipts
        Output:
            ["Unlimited Swipes", "See Who Likes You", "Read Receipts"]
        """
        if not obj.features:
            return []

        raw = obj.features.replace("\r", "").strip()
        parts = [
            p.strip().lower() for p in raw.replace("\n", ",").split(",") if p.strip()
        ]
        labeled = [FEATURE_LABELS.get(p, p.replace("_", " ").title()) for p in parts]
        return labeled


class PremiumSubscriptionSerializer(serializers.ModelSerializer):
    tier = PremiumTierSerializer(read_only=True)
    days_remaining = serializers.SerializerMethodField()

    class Meta:
        model = PremiumSubscription
        fields = [
            "id",
            "tier",
            "billing_cycle",
            "status",
            "end_date",
            "auto_renew",
            "days_remaining",
        ]

    def get_days_remaining(self, obj):
        if not obj.end_date:
            return 0
        end_value = obj.end_date
        if isinstance(end_value, datetime):
            end_dt = end_value
        else:
            current_tz = timezone.get_current_timezone()
            end_dt = timezone.make_aware(
                datetime.combine(end_value, datetime.min.time()), current_tz
            )
        diff = end_dt - timezone.now()
        return max(0, diff.days)


class SubscriptionCreateSerializer(serializers.Serializer):
    tier_id = serializers.IntegerField()
    billing_cycle = serializers.ChoiceField(
        choices=[("monthly", "Monthly"), ("annual", "Annual")]
    )
    payment_method_id = serializers.CharField(
        required=False, allow_blank=True, allow_null=True, default=None
    )

    def validate_tier_id(self, value):
        from payment.models import PremiumTier

        if not PremiumTier.objects.filter(id=value, is_active=True).exists():
            raise serializers.ValidationError("Invalid or inactive premium tier.")
        return value


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = [
            "id",
            "amount",
            "payment_method",
            "payment_type",
            "status",
            "reference",
            "metadata",
            "created_at",
        ]
        read_only_fields = ["id", "created_at", "status"]


class CoinPackageSerializer(serializers.ModelSerializer):
    total_coins = serializers.IntegerField(read_only=True)

    class Meta:
        model = CoinPackage
        fields = ["id", "name", "coins", "bonus_coins", "total_coins", "price"]


class CoinTransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = CoinTransaction
        fields = ["id", "transaction_type", "coins", "description", "created_at"]
