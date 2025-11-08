from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.conf import settings
from decimal import Decimal

from common.services import PaymentService
from .models import (
    CoinPackage,
    CoinTransaction,
    Payment,
    PremiumTier,
    spend_coins,
)
from .serializers import (
    CoinPackageSerializer,
    CoinTransactionSerializer,
    PaymentSerializer,
)


class PaymentAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        """Initialize payment for premium subscription"""
        try:
            tier_id = request.data.get("tier_id")
            billing_cycle = request.data.get("billing_cycle")
            payment_method_id = request.data.get("payment_method_id", "")

            try:
                tier = PremiumTier.objects.get(id=tier_id, is_active=True)
            except PremiumTier.DoesNotExist:
                return Response(
                    {"error": "Invalid subscription tier"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            amount = tier.get_price(billing_cycle)

            payment_method = (
                payment_method_id.split(":")[0] if payment_method_id else None
            )

            payment_data = PaymentService.initialize_payment(
                user=request.user,
                amount=amount,
                tier_name=tier.name,
                billing_cycle=billing_cycle,
                payment_method=payment_method,
            )

            payment = Payment.objects.create(
                user=request.user,
                amount=amount,
                payment_method=payment_method_id.split(":")[0],
                payment_type="subscription",
                status="pending",
                paystack_reference=payment_data.get("reference"),
                paystack_access_code=payment_data.get("access_code"),
                metadata={
                    "tier_name": tier.name,
                    "billing_cycle": billing_cycle,
                    "payment_method": payment_method_id,
                },
            )

            serializer = PaymentSerializer(payment)
            return Response(
                {
                    "payment": serializer.data,
                    "authorization_url": payment_data["authorization_url"],
                }
            )

        except Exception as e:
            return Response(
                {"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def get(self, request):
        """Get user's payment history"""
        payments = Payment.objects.filter(user=request.user).order_by("-created_at")
        serializer = PaymentSerializer(payments, many=True)
        return Response(serializer.data)


class CoinPackageListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        packages = CoinPackage.objects.filter(is_active=True)
        serializer = CoinPackageSerializer(packages, many=True)
        return Response(serializer.data)


class InitiateCoinPurchaseView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        package_id = request.data.get("package_id")
        payment_method = request.data.get("payment_method", "paystack")
        package = get_object_or_404(CoinPackage, pk=package_id, is_active=True)

        # Initialize payment via Paystack
        payment_data = PaymentService.initialize_payment(
            user=request.user,
            amount=package.price,
            tier_name="coins",
            billing_cycle="one_time",
            payment_method=payment_method,
            extra_metadata={
                "coin_package_id": package.id,
                "purchase_type": "coin_purchase",
            },
        )

        # Persist local payment record
        Payment.objects.create(
            user=request.user,
            amount=package.price,
            payment_method=payment_method,
            payment_type="coin_purchase",
            status="pending",
            paystack_reference=payment_data.get("reference"),
            paystack_access_code=payment_data.get("access_code"),
            metadata={
                "coin_package_id": package.id,
                "purchase_type": "coin_purchase",
            },
        )

        return Response(
            {
                "checkout": {
                    "authorization_url": payment_data.get("authorization_url"),
                    "reference": payment_data.get("reference"),
                    "amount": str(package.price),
                    "amount_kobo": int(Decimal(package.price) * 100),
                }
            }
        )


class CoinTransactionListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        transactions = CoinTransaction.objects.filter(user=request.user)
        serializer = CoinTransactionSerializer(transactions, many=True)
        return Response(serializer.data)


class SpendCoinsView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        coins = int(request.data.get("coins", 0))
        description = request.data.get("description", "")
        try:
            spend_coins(request.user, coins, description)
            return Response({"success": True})
        except ValueError as e:
            return Response(
                {"success": False, "error": str(e)}, status=status.HTTP_400_BAD_REQUEST
            )
