from django.utils import timezone
from payment.models import PremiumSubscription
from profiles.models import UserProfile


class SubscriptionMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            subscription = (
                PremiumSubscription.objects.filter(
                    user=request.user, status="completed"
                )
                .order_by("-end_date")
                .first()
            )
            if subscription and subscription.end_date >= timezone.now():
                request.user.is_subscribed = True
            else:
                request.user.is_subscribed = False
        response = self.get_response(request)
        return response


class CoinMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            try:
                user_profile = UserProfile.objects.get(user=request.user)
                request.user.coins = user_profile.usercoins
            except UserProfile.DoesNotExist:
                request.user.coins = 0
        response = self.get_response(request)
        return response


def deduct_coins(user, coins):
    try:
        user_profile = UserProfile.objects.get(user=user)
        if user_profile.usercoins >= coins:
            user_profile.usercoins -= coins
            user_profile.save()
            return True
        else:
            return False
    except UserProfile.DoesNotExist:
        return False
