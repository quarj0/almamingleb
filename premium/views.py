import logging
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from common.premium import PremiumFeatures
from common.services import PaymentService, ProfileService
from common.utils import CacheManager
from payment.models import Payment, PremiumSubscription, PremiumTier
from premium.serializers import (
    PremiumSubscriptionSerializer,
    PremiumTierSerializer,
    SubscriptionCreateSerializer,
)
from profiles.serializers import ProfileBoostSerializer

logger = logging.getLogger(__name__)


class PremiumAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        try:
            cache_key = CacheManager.get_cache_key("premium", request.user.id)
            cached_premium = CacheManager.get_cache(cache_key)
            if cached_premium:
                return Response(cached_premium)

            tiers = PremiumTier.objects.filter(is_active=True)
            tier_serializer = PremiumTierSerializer(tiers, many=True)

            subscription = None
            subscription_data = None
            try:
                subscription = request.user.premium_subscription
                subscription_data = PremiumSubscriptionSerializer(subscription).data
            except Exception:
                pass

            # Get resolved features for current subscription
            effective_features = PremiumFeatures.get_effective_feature_map(
                request.user
            )

            payload = {
                "tiers": tier_serializer.data,
                "current_subscription": subscription_data,
                "is_premium": subscription.is_active if subscription else False,
                "features": effective_features,
                "current_features": effective_features,
            }
            CacheManager.set_cache(cache_key, payload, timeout=300)
            return Response(payload)

        except Exception as exc:
            logger.error("Premium get error: %s", exc)
            return Response(
                {"error": "Failed to load premium data"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def post(self, request, action):
        if action == "subscribe":
            return self.create_subscription(request)
        if action == "cancel":
            return self.cancel_subscription(request)
        if action == "boost":
            return self.boost_profile(request)
        if action == "confirm":
            return self.confirm_subscription(request)
        return Response({"error": "Invalid action"}, status=status.HTTP_400_BAD_REQUEST)

    def create_subscription(self, request):
        serializer = SubscriptionCreateSerializer(data=request.data)
        if serializer.is_valid():
            try:
                subscription_data = PaymentService.create_subscription(
                    user=request.user,
                    tier_id=serializer.validated_data["tier_id"],
                    payment_method_id=serializer.validated_data["payment_method_id"],
                    billing_cycle=serializer.validated_data["billing_cycle"],
                )

                subscription = PremiumSubscription.objects.get(
                    id=subscription_data["subscription_id"]
                )
                response_serializer = PremiumSubscriptionSerializer(subscription)
                CacheManager.invalidate_cache("premium", request.user.id)
                CacheManager.invalidate_cache("profile:stats", request.user.id)
                CacheManager.invalidate_cache("profile:viewers", request.user.id)
                return Response(
                    {
                        "success": True,
                        "message": "Subscription created successfully!",
                        "checkout": {
                            "authorization_url": subscription_data[
                                "authorization_url"
                            ],
                            "reference": subscription_data["reference"],
                            "amount": subscription_data.get("amount"),
                            "amount_kobo": subscription_data.get("amount_kobo"),
                        },
                        "subscription": response_serializer.data,
                    },
                    status=status.HTTP_201_CREATED,
                )

            except Exception as exc:
                logger.error("Subscription creation error: %s", exc)
                return Response(
                    {"error": "Failed to create subscription. Please try again."},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def cancel_subscription(self, request):
        try:
            if not hasattr(request.user, "premium_subscription"):
                return Response(
                    {"error": "No active subscription found"},
                    status=status.HTTP_404_NOT_FOUND,
                )

            success = PaymentService.cancel_subscription(request.user)
            if success:
                CacheManager.invalidate_cache("premium", request.user.id)
                CacheManager.invalidate_cache("profile:stats", request.user.id)
                CacheManager.invalidate_cache("profile:viewers", request.user.id)
                return Response(
                    {
                        "success": True,
                        "message": "Subscription will end at the current period",
                    }
                )

            return Response(
                {"error": "Failed to cancel subscription"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        except Exception as exc:
            logger.error("Subscription cancellation error: %s", exc)
            return Response(
                {"error": "Failed to cancel subscription"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def confirm_subscription(self, request):
        reference = request.data.get("reference") or request.data.get(
            "paystack_reference"
        )
        if not reference:
            return Response(
                {"error": "Payment reference is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        subscription = getattr(request.user, "premium_subscription", None)
        if not subscription:
            return Response(
                {"error": "No pending subscription found for this account."},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            verification = PaymentService.verify_payment(reference)
        except Exception as exc:
            logger.error("Payment verification failed: %s", exc, exc_info=True)
            return Response(
                {"error": "Unable to verify payment at this time."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        if (verification or {}).get("status") != "success":
            return Response(
                {"error": "Payment is not completed yet."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        customer_email = (verification.get("customer") or {}).get("email")
        if customer_email and customer_email.lower() != request.user.email.lower():
            return Response(
                {"error": "Payment reference does not belong to your account."},
                status=status.HTTP_403_FORBIDDEN,
            )

        payment = (
            Payment.objects.filter(
                user=request.user, paystack_reference=reference
            )
            .order_by("-created_at")
            .first()
        )
        if payment:
            metadata = payment.metadata or {}
            metadata.update(
                {
                    "verified_inline": True,
                    "paystack_status": verification.get("status"),
                }
            )
            payment.status = "completed"
            payment.metadata = metadata
            payment.provider_response = verification
            payment.completed_at = timezone.now()
            payment.save(
                update_fields=[
                    "status",
                    "metadata",
                    "provider_response",
                    "completed_at",
                ]
            )

        PaymentService.activate_premium_features(request.user)
        subscription.refresh_from_db()

        CacheManager.invalidate_cache("premium", request.user.id)
        CacheManager.invalidate_cache("profile:stats", request.user.id)
        CacheManager.invalidate_cache("profile:viewers", request.user.id)

        features = PremiumFeatures.get_effective_feature_map(request.user)
        subscription_data = PremiumSubscriptionSerializer(subscription).data

        return Response(
            {
                "success": True,
                "message": "Subscription confirmed successfully.",
                "subscription": subscription_data,
                "features": features,
            }
        )

    def boost_profile(self, request):
        try:
            boost = ProfileService.boost_profile(request.user)
            serializer = ProfileBoostSerializer(boost)
            CacheManager.invalidate_cache("premium", request.user.id)
            CacheManager.invalidate_cache("profile:stats", request.user.id)
            return Response(
                {
                    "success": True,
                    "message": "Profile boosted for 30 minutes!",
                    "boost": serializer.data,
                }
            )
        except Exception as exc:
            return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
