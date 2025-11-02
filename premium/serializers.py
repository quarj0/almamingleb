from rest_framework import serializers
from django.utils import timezone

from payment.models import PremiumSubscription, PremiumTier


class PremiumTierSerializer(serializers.ModelSerializer):
    class Meta:
        model = PremiumTier
        fields = "__all__"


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
        if obj.end_date:
            days = (obj.end_date - timezone.now().date()).days
            return max(0, days)
        return 0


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
