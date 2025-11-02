from datetime import datetime

from django.utils import timezone
from rest_framework import serializers

from payment.models import PremiumSubscription, PremiumTier

FEATURE_LABELS = {
    "unlimited_swipes": "Unlimited swipes",
    "see_likes": "See who likes you",
    "advanced_filters": "Advanced filters",
    "priority_matching": "Priority matching",
    "read_receipts": "Read receipts",
    "profile_themes": "Exclusive profile themes",
    "incognito_mode": "Incognito browsing",
}

QUANTITY_FEATURES = {
    "monthly_boosts": ("monthly profile boost", "monthly profile boosts"),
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
        raw_features = obj.features or []

        if isinstance(raw_features, list):
            return [self._stringify_feature(value) for value in raw_features if value]

        if isinstance(raw_features, dict):
            formatted = []
            for key, value in raw_features.items():
                candidate = self._format_from_mapping(key, value)
                if candidate:
                    formatted.append(candidate)
            return formatted

        if isinstance(raw_features, str):
            return [raw_features]

        return []

    def _format_from_mapping(self, key, value):
        if value in (None, "", False, 0):
            return None

        label = FEATURE_LABELS.get(key) or key.replace("_", " ").strip().capitalize()

        if key in QUANTITY_FEATURES and isinstance(value, (int, float)):
            if value <= 0:
                return None
            singular, plural = QUANTITY_FEATURES[key]
            unit_label = singular if int(value) == 1 else plural
            value_int = int(value) if float(value).is_integer() else value
            return f"{value_int} {unit_label}"

        if isinstance(value, bool):
            return label if value else None

        if isinstance(value, (int, float)):
            value_int = int(value) if float(value).is_integer() else value
            return f"{value_int} {label.lower()}"

        if isinstance(value, (list, tuple, set)):
            items = [
                self._stringify_feature(item) for item in value if item not in (None, "")
            ]
            return ", ".join(items) if items else None

        return self._stringify_feature(value)

    @staticmethod
    def _stringify_feature(value):
        if isinstance(value, str):
            return value
        if isinstance(value, bool):
            return "Available" if value else ""
        if isinstance(value, (int, float)):
            value_int = int(value) if float(value).is_integer() else value
            return str(value_int)
        if isinstance(value, dict):
            return ", ".join(
                f"{k}: {v}" for k, v in value.items() if v not in (None, "", False)
            )
        return str(value)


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
        try:
            PremiumTier.objects.get(id=value)
        except PremiumTier.DoesNotExist:
            raise serializers.ValidationError("Invalid premium tier.")
        return value
