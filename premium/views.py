import logging
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from common.services import PaymentService, ProfileService
from common.utils import CacheManager
from payment.models import PremiumSubscription, PremiumTier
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

            # Get available features for current subscription
            features = {}
            if subscription and subscription.is_active():
                features = subscription.tier.features

            payload = {
                "tiers": tier_serializer.data,
                "current_subscription": subscription_data,
                "is_premium": subscription.is_active() if subscription else False,
                "features": features,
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
