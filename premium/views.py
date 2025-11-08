import logging
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from common.premium import PremiumFeatures
from common.services import PaymentService, ProfileService
from common.utils import CacheManager
from payment.models import Payment, PremiumSubscription, PremiumTier
from payment.serializers import PremiumTierSerializer  # now lives under payment
from premium.serializers import (
    PremiumSubscriptionSerializer,
    SubscriptionCreateSerializer,
)
from profiles.serializers import ProfileBoostSerializer

logger = logging.getLogger(__name__)


class PremiumAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        """Return all premium tiers, active subscription, and current features."""
        try:
            cache_key = CacheManager.get_cache_key("premium", request.user.id)
            cached = CacheManager.get_cache(cache_key)
            if cached:
                return Response(cached)

            # Some DBs may not have the is_active column (older migrations). Fetch all to avoid FieldError.
            try:
                tiers = PremiumTier.objects.all()
            except Exception:
                tiers = PremiumTier.objects.all()
            tier_data = PremiumTierSerializer(tiers, many=True).data

            subscription = getattr(request.user, "premium_subscription", None)
            subscription_data = (
                PremiumSubscriptionSerializer(subscription).data
                if subscription
                else None
            )

            features = PremiumFeatures.get_effective_feature_map(request.user)

            payload = {
                "tiers": tier_data,
                "current_subscription": subscription_data,
                "is_premium": bool(subscription and subscription.is_active),
                "features": features,
            }

            CacheManager.set_cache(cache_key, payload, timeout=300)
            return Response(payload)

        except Exception as exc:
            logger.error("Premium GET error: %s", exc, exc_info=True)
            return Response(
                {"error": "Failed to load premium data"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def post(self, request, action):
        if action == "subscribe":
            return self.create_subscription(request)
        if action == "cancel":
            return self.cancel_subscription(request)
        if action == "confirm":
            return self.confirm_subscription(request)
        if action == "boost":
            return self.boost_profile(request)
        return Response({"error": "Invalid action"}, status=status.HTTP_400_BAD_REQUEST)

    def create_subscription(self, request):
        """Initialize a Paystack subscription checkout session."""
        serializer = SubscriptionCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        try:
            sub_data = PaymentService.create_subscription(
                user=request.user,
                tier_id=serializer.validated_data["tier_id"],
                payment_method_id=serializer.validated_data.get("payment_method_id"),
                billing_cycle=serializer.validated_data["billing_cycle"],
            )

            subscription = PremiumSubscription.objects.filter(
                id=sub_data.get("subscription_id")
            ).first()
            sub_serializer = (
                PremiumSubscriptionSerializer(subscription).data
                if subscription
                else None
            )

            CacheManager.invalidate_cache("premium", request.user.id)
            CacheManager.invalidate_cache("profile:stats", request.user.id)
            CacheManager.invalidate_cache("profile:viewers", request.user.id)

            return Response(
                {
                    "success": True,
                    "message": "Subscription initialized successfully.",
                    "checkout": {
                        "authorization_url": sub_data.get("authorization_url"),
                        "reference": sub_data.get("reference"),
                        "amount": sub_data.get("amount"),
                        "amount_kobo": sub_data.get("amount_kobo"),
                    },
                    "subscription": sub_serializer,
                },
                status=status.HTTP_201_CREATED,
            )

        except Exception as exc:
            logger.error("Subscription creation error: %s", exc, exc_info=True)
            return Response(
                {"error": "Failed to create subscription."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def cancel_subscription(self, request):
        """Cancel an active subscription."""
        subscription = getattr(request.user, "premium_subscription", None)
        if not subscription:
            return Response(
                {"error": "No active subscription found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            success = PaymentService.cancel_subscription(request.user)
            if not success:
                return Response(
                    {"error": "Unable to cancel subscription."},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

            CacheManager.invalidate_cache("premium", request.user.id)
            CacheManager.invalidate_cache("profile:stats", request.user.id)
            CacheManager.invalidate_cache("profile:viewers", request.user.id)

            return Response(
                {
                    "success": True,
                    "message": "Subscription will remain active until the current period ends.",
                }
            )

        except Exception as exc:
            logger.error("Cancel subscription error: %s", exc, exc_info=True)
            return Response(
                {"error": "Failed to cancel subscription."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def confirm_subscription(self, request):
        """Confirm and activate a Paystack subscription after payment success."""
        reference = request.data.get("reference") or request.data.get(
            "paystack_reference"
        )
        if not reference:
            return Response(
                {"error": "Payment reference is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        subscription = getattr(request.user, "premium_subscription", None)
        if not subscription:
            return Response(
                {"error": "No pending subscription found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        try:
            verification = PaymentService.verify_payment(reference)
            if (verification or {}).get("status") != "success":
                return Response(
                    {"error": "Payment not yet completed."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            payment = Payment.objects.filter(
                user=request.user, paystack_reference=reference
            ).first()
            if payment:
                payment.status = "completed"
                payment.provider_response = verification
                payment.completed_at = timezone.now()
                payment.save(
                    update_fields=["status", "provider_response", "completed_at"]
                )

            PaymentService.activate_premium_features(request.user)
            subscription.refresh_from_db()

            CacheManager.invalidate_cache("premium", request.user.id)
            CacheManager.invalidate_cache("profile:stats", request.user.id)
            CacheManager.invalidate_cache("profile:viewers", request.user.id)

            return Response(
                {
                    "success": True,
                    "message": "Subscription confirmed successfully.",
                    "subscription": PremiumSubscriptionSerializer(subscription).data,
                    "features": PremiumFeatures.get_effective_feature_map(request.user),
                }
            )

        except Exception as exc:
            logger.error("Confirm subscription error: %s", exc, exc_info=True)
            return Response(
                {"error": "Failed to confirm subscription."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def boost_profile(self, request):
        """Trigger a profile boost."""
        try:
            boost = ProfileService.boost_profile(request.user)
            data = ProfileBoostSerializer(boost).data
            CacheManager.invalidate_cache("premium", request.user.id)
            CacheManager.invalidate_cache("profile:stats", request.user.id)
            return Response(
                {
                    "success": True,
                    "message": "Profile boosted for 30 minutes.",
                    "boost": data,
                }
            )
        except Exception as exc:
            logger.error("Boost profile error: %s", exc, exc_info=True)
            return Response({"error": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
