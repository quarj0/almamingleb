from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.conf import settings
from decimal import Decimal

from common.services import PaymentService
from .models import Payment, PremiumTier
from .serializers import PaymentSerializer


class PaymentAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        """Initialize payment for premium subscription"""
        try:
            tier_id = request.data.get("tier_id")
            billing_cycle = request.data.get("billing_cycle")
            payment_method_id = request.data.get("payment_method_id", "")

            # Validate tier
            try:
                tier = PremiumTier.objects.get(id=tier_id, is_active=True)
            except PremiumTier.DoesNotExist:
                return Response(
                    {"error": "Invalid subscription tier"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Get price based on billing cycle
            amount = tier.get_price(billing_cycle)

            # Get the payment method type (e.g., card, bank_transfer, mtn_momo)
            payment_method = (
                payment_method_id.split(":")[0] if payment_method_id else None
            )

            # Initialize payment with Paystack
            payment_data = PaymentService.initialize_payment(
                user=request.user,
                amount=amount,
                tier_name=tier.name,
                billing_cycle=billing_cycle,
                payment_method=payment_method,
            )

            # Create payment record
            payment = Payment.objects.create(
                user=request.user,
                amount=amount,
                payment_method=payment_method_id.split(":")[0],
                status="pending",
                reference=payment_data["reference"],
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
