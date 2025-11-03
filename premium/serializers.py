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
    "super_likes": "Super likes",
    "monthly_boosts": "Profile boosts",
}

CYCLE_ORDER = ("monthly", "annual")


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
        features = obj.features

        if not isinstance(features, dict):
            return self._fallback_features(features)

        display = []

        # Boolean highlights
        for key in (
            "see_likes",
            "advanced_filters",
            "priority_matching",
            "read_receipts",
            "profile_themes",
            "incognito_mode",
        ):
            formatted = self._format_boolean_feature(key, features.get(key))
            if formatted:
                display.append(formatted)

        unlimited_note = self._format_unlimited_swipes(features.get("unlimited_swipes"))
        if unlimited_note:
            display.append(unlimited_note)

        daily_swipes = self._format_cycle_metric(
            "daily_swipe_cap", features.get("daily_swipe_cap"), suffix=" swipes/day"
        )
        if daily_swipes:
            display.append(daily_swipes)

        boosts = self._format_cycle_metric(
            "monthly_boosts", features.get("monthly_boosts"), label="Profile boosts"
        )
        if boosts:
            display.append(boosts)

        super_likes = self._format_cycle_metric(
            "super_likes", features.get("super_likes"), label="Super likes"
        )
        if super_likes:
            display.append(super_likes)

        return display

    def _fallback_features(self, raw_features):
        if isinstance(raw_features, list):
            return [str(item) for item in raw_features if item]
        if isinstance(raw_features, str):
            return [raw_features]
        if raw_features:
            return [str(raw_features)]
        return []

    def _format_boolean_feature(self, key, value):
        label = FEATURE_LABELS.get(key, key.replace("_", " ").title())
        if isinstance(value, dict):
            active_cycles = [
                cycle.capitalize()
                for cycle in CYCLE_ORDER
                if value.get(cycle) is True
            ]
            if not active_cycles:
                return None
            return f"{label} ({', '.join(active_cycles)})" if len(
                active_cycles
            ) < len(CYCLE_ORDER) else label
        if value:
            return label
        return None

    def _format_unlimited_swipes(self, value):
        if value is None:
            return None

        if isinstance(value, dict):
            cycles = [
                cycle.capitalize()
                for cycle in CYCLE_ORDER
                if value.get(cycle) is True
            ]
            if not cycles:
                return None
            if len(cycles) == len(CYCLE_ORDER):
                return FEATURE_LABELS["unlimited_swipes"]
            return f"{FEATURE_LABELS['unlimited_swipes']} ({', '.join(cycles)})"

        if value is True:
            return FEATURE_LABELS["unlimited_swipes"]
        return None

    def _format_cycle_metric(self, key, value, *, label=None, suffix=""):
        if value in (None, "", False, 0):
            return None

        label = label or FEATURE_LABELS.get(key, key.replace("_", " ").title())
        cycle_values = self._normalise_cycle_dict(value)
        parts = []

        for cycle in CYCLE_ORDER:
            if cycle not in cycle_values:
                continue
            cycle_value = cycle_values[cycle]

            if cycle_value is None:
                if key == "daily_swipe_cap":
                    parts.append(f"{cycle.capitalize()}: Unlimited")
                continue

            if cycle_value in ("", False, 0):
                continue

            formatted_value = (
                int(cycle_value)
                if isinstance(cycle_value, (int, float)) and float(cycle_value).is_integer()
                else cycle_value
            )
            unit = suffix or ""
            parts.append(f"{cycle.capitalize()}: {formatted_value}{unit}")

        if not parts:
            return None

        return f"{label} • " + " • ".join(parts)

    @staticmethod
    def _normalise_cycle_dict(value):
        if isinstance(value, dict):
            return {cycle: value.get(cycle) for cycle in CYCLE_ORDER if cycle in value}

        return {cycle: value for cycle in CYCLE_ORDER}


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
