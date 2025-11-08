from rest_framework import serializers
from .models import CoinPackage, CoinTransaction, Payment, PremiumTier


class PremiumTierSerializer(serializers.ModelSerializer):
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
            "is_active",
        ]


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


class SubscriptionPaymentSerializer(serializers.Serializer):
    tier_id = serializers.IntegerField()
    billing_cycle = serializers.ChoiceField(choices=["monthly", "annual"])
    payment_method_id = serializers.CharField()



class CoinPackageSerializer(serializers.ModelSerializer):
    total_coins = serializers.IntegerField(read_only=True)

    class Meta:
        model = CoinPackage
        fields = ["id", "name", "coins", "bonus_coins", "total_coins", "price"]


class CoinTransactionSerializer(serializers.ModelSerializer):
    class Meta:
        model = CoinTransaction
        fields = ["id", "transaction_type", "coins", "description", "created_at"]
