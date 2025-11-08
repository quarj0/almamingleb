import logging
from django.utils import timezone
from django.core.cache import cache
from .models import PremiumSubscription
from profiles.models import UserProfile
from django.db import transaction

logger = logging.getLogger(__name__)


class SubscriptionMiddleware:
    """
    Attach a boolean flag `is_subscribed` to authenticated users
    based on active premium subscriptions.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user and user.is_authenticated:
            try:
                cache_key = f"user:{user.id}:is_subscribed"
                cached_status = cache.get(cache_key)
                if cached_status is not None:
                    user.is_subscribed = cached_status
                else:
                    sub = (
                        PremiumSubscription.objects.filter(user=user, status="active")
                        .order_by("-end_date")
                        .first()
                    )
                    active = bool(sub and sub.end_date >= timezone.now())
                    user.is_subscribed = active
                    cache.set(cache_key, active, 300)
            except Exception as e:
                logger.warning(f"Subscription check failed for user {user.id}: {e}")
                user.is_subscribed = False

        response = self.get_response(request)
        return response


class CoinMiddleware:
    """
    Attach the current coin balance to authenticated users.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user and user.is_authenticated:
            try:
                cache_key = f"user:{user.id}:coins"
                cached_coins = cache.get(cache_key)
                if cached_coins is not None:
                    user.coins = cached_coins
                else:
                    profile = UserProfile.objects.get(user=user)
                    user.coins = profile.usercoins
                    cache.set(cache_key, user.coins, 300)
            except UserProfile.DoesNotExist:
                user.coins = 0
            except Exception as e:
                logger.warning(f"CoinMiddleware error for user {user.id}: {e}")
                user.coins = 0

        response = self.get_response(request)
        return response


def deduct_coins(user, coins):
    """
    Safely deduct coins from a user's balance atomically.
    Returns True if deduction succeeded, False otherwise.
    """
    try:
        with transaction.atomic():
            profile = UserProfile.objects.select_for_update().get(user=user)
            if profile.usercoins < coins:
                return False
            profile.usercoins -= coins
            profile.save(update_fields=["usercoins"])
            cache.delete(f"user:{user.id}:coins")
            return True
    except UserProfile.DoesNotExist:
        logger.error(f"Deduct coins failed: profile not found for user {user.id}")
        return False
    except Exception as e:
        logger.error(f"Error deducting coins for user {user.id}: {e}")
        return False
