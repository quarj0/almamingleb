from django.shortcuts import get_object_or_404
from rest_framework import status
import logging
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.conf import settings
from decimal import Decimal

from common.services import PaymentService
from common.utils import CacheManager
from payment.models import handle_coin_purchase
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
            if not request.user.email or "@" not in request.user.email:
                return Response(
                    {
                        "error": "Please add a valid email to your account before subscribing."
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )
            tier_id = request.data.get("tier_id")
            billing_cycle = request.data.get("billing_cycle")
            payment_method_id = request.data.get("payment_method_id", "")
            override_email = (request.data.get("override_email") or "").strip() or None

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
                override_email=override_email,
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
        if not request.user.email or "@" not in request.user.email:
            return Response(
                {
                    "error": "Please add a valid email to your account before purchasing coins."
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        package_id = request.data.get("package_id")
        payment_method = request.data.get("payment_method", "paystack")
        override_email = (request.data.get("override_email") or "").strip() or None
        package = get_object_or_404(CoinPackage, pk=package_id, is_active=True)

        # Initialize payment via Paystack
        payment_data = PaymentService.initialize_payment(
            user=request.user,
            amount=package.price,
            tier_name="coins",
            billing_cycle="one_time",
            payment_method=payment_method,
            override_email=override_email,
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


class ConfirmCoinPurchaseView(APIView):
    permission_classes = [IsAuthenticated]
    logger = logging.getLogger(__name__)

    def post(self, request):
        reference = request.data.get("reference") or request.data.get(
            "paystack_reference"
        )
        if not reference:
            return Response(
                {"error": "Payment reference is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            verification = PaymentService.verify_payment(reference)
        except Exception as exc:
            ConfirmCoinPurchaseView.logger.error(
                "Coin confirm verify error for %s: %s", reference, exc
            )
            msg = str(exc)
            code = "verification_failed"
            http = status.HTTP_400_BAD_REQUEST
            if "transaction_not_found" in msg or "reference not found" in msg.lower():
                code = "reference_not_found"
                http = status.HTTP_404_NOT_FOUND
            return Response(
                {"error": f"Verify failed: {msg}", "code": code}, status=http
            )

        status_text = (verification or {}).get("status")
        if status_text != "success":
            retry_payload = None
            if status_text in ("abandoned", "failed", "reversed"):
                p = (
                    Payment.objects.filter(
                        user=request.user, paystack_reference=reference
                    )
                    .order_by("-created_at")
                    .first()
                )
                pkg_id = None
                if p and isinstance(p.metadata, dict):
                    pkg_id = p.metadata.get("coin_package_id") or p.metadata.get(
                        "package_id"
                    )
                if pkg_id:
                    from decimal import Decimal
                    from payment.models import CoinPackage

                    try:
                        pkg = CoinPackage.objects.get(id=pkg_id, is_active=True)
                        checkout = PaymentService.initialize_payment(
                            user=request.user,
                            amount=Decimal(pkg.price),
                            tier_name="coins",
                            billing_cycle="one_time",
                            payment_method=p.payment_method,
                            extra_metadata={
                                "coin_package_id": pkg.id,
                                "purchase_type": "coin_purchase",
                            },
                        )
                        Payment.objects.create(
                            user=request.user,
                            amount=pkg.price,
                            payment_method=p.payment_method,
                            payment_type="coin_purchase",
                            status="pending",
                            paystack_reference=checkout.get("reference"),
                            metadata={
                                "coin_package_id": pkg.id,
                                "purchase_type": "coin_purchase",
                            },
                        )
                        retry_payload = {
                            "authorization_url": checkout.get("authorization_url"),
                            "reference": checkout.get("reference"),
                            "amount_kobo": checkout.get("amount_kobo"),
                        }
                    except Exception as e:
                        ConfirmCoinPurchaseView.logger.error("Retry init failed: %s", e)

            body = {
                "error": f"Payment is not completed yet (status: {status_text}).",
                "code": "not_completed",
            }
            if retry_payload:
                body["retry_checkout"] = retry_payload
            return Response(body, status=status.HTTP_400_BAD_REQUEST)

        # Prefer existing Payment created for this user during checkout
        payment = (
            Payment.objects.filter(user=request.user, paystack_reference=reference)
            .order_by("-created_at")
            .first()
        )

        if not payment:
            customer_email = (verification.get("customer") or {}).get("email")
            if (
                customer_email
                and request.user.email
                and customer_email.lower() != request.user.email.lower()
            ):
                return Response(
                    {"error": "Payment reference does not belong to your account."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            payment = (
                Payment.objects.filter(paystack_reference=reference)
                .order_by("-created_at")
                .first()
            )
            if not payment or payment.user_id != request.user.id:
                return Response(
                    {"error": "Payment not found for this account."},
                    status=status.HTTP_404_NOT_FOUND,
                )

        payment.status = "completed"
        payment.provider_response = verification
        payment.save(update_fields=["status", "provider_response"])

        try:
            handle_coin_purchase(payment)
        except Exception as exc:
            return Response(
                {"error": f"Payment verified but crediting failed: {exc}"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        CacheManager.invalidate_cache("profile:stats", request.user.id)
        return Response({"success": True, "message": "Coins credited."})
