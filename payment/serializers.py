from rest_framework import serializers
from .models import CoinPackage, CoinTransaction, Payment, PremiumTier


class PremiumTierSerializer(serializers.ModelSerializer):
    feature_list = serializers.SerializerMethodField()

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
            "feature_list",
            "is_active",
        ]

    def get_feature_list(self, obj):
        return obj.feature_list()


class PaymentSerializer(serializers.ModelSerializer):
    user_email = serializers.SerializerMethodField()
    readable_status = serializers.CharField(source="get_status_display", read_only=True)
    readable_type = serializers.CharField(
        source="get_payment_type_display", read_only=True
    )
    readable_method = serializers.CharField(
        source="get_payment_method_display", read_only=True
    )

    class Meta:
        model = Payment
        fields = [
            "id",
            "amount",
            "currency",
            "payment_method",
            "readable_method",
            "payment_type",
            "readable_type",
            "status",
            "readable_status",
            "reference",
            "paystack_reference",
            "metadata",
            "email",
            "user_email",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "created_at",
            "updated_at",
            "status",
            "paystack_reference",
            "reference",
            "email",
            "user_email",
        ]

    def get_user_email(self, obj):
        """Return the verified user email fallback."""
        if getattr(obj, "email", None):
            return obj.email
        if hasattr(obj, "user") and getattr(obj.user, "email", None):
            return obj.user.email
        return None


class SubscriptionPaymentSerializer(serializers.Serializer):
    tier_id = serializers.IntegerField()
    billing_cycle = serializers.ChoiceField(choices=["monthly", "annual"])
    payment_method_id = serializers.CharField()


class CoinPackageSerializer(serializers.ModelSerializer):
    total_coins = serializers.IntegerField(read_only=True)

    class Meta:
        model = CoinPackage
        fields = [
            "id",
            "name",
            "coins",
            "bonus_coins",
            "total_coins",
            "price",
            "is_active",
        ]


class CoinTransactionSerializer(serializers.ModelSerializer):
    direction = serializers.SerializerMethodField()
    formatted_date = serializers.DateTimeField(
        source="created_at", format="%b %d, %Y • %H:%M", read_only=True
    )

    class Meta:
        model = CoinTransaction
        fields = [
            "id",
            "transaction_type",
            "coins",
            "direction",
            "description",
            "formatted_date",
        ]

    def get_direction(self, obj):
        return "credit" if obj.coins > 0 else "debit"
