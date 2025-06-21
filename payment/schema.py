import graphene
from graphene_django import DjangoObjectType
from .models import Payment
from accounts.models import PremiumTier, PremiumSubscription


class PaymentType(DjangoObjectType):
    class Meta:
        model = Payment
        fields = '__all__'


class PremiumTierType(DjangoObjectType):
    class Meta:
        model = PremiumTier
        fields = '__all__'


class PremiumSubscriptionType(DjangoObjectType):
    class Meta:
        model = PremiumSubscription
        fields = '__all__'

# Input Types


class PaymentInput(graphene.InputObjectType):
    amount = graphene.Decimal(required=True)
    email = graphene.String(required=True)
    phone_number = graphene.String(required=True)
    # 'mtn_momo', 'vodafone_cash', 'airteltigo_money'
    payment_method = graphene.String(required=True)


class SubscriptionPaymentInput(graphene.InputObjectType):
    tier_id = graphene.ID(required=True)
    billing_cycle = graphene.String(required=True)  # 'monthly', 'annual'
    phone_number = graphene.String(required=True)
    payment_method = graphene.String(required=True)


class CoinPurchaseInput(graphene.InputObjectType):
    coin_package = graphene.String(required=True)  # 'small', 'medium', 'large'
    phone_number = graphene.String(required=True)
    payment_method = graphene.String(required=True)


# Query Class

class PaymentQuery(graphene.ObjectType):
    payments = graphene.List(PaymentType)
    payment = graphene.Field(
        PaymentType, reference=graphene.String(required=True))
    premium_tiers = graphene.List(PremiumTierType)
    user_subscription = graphene.Field(PremiumSubscriptionType)
    coin_packages = graphene.List(graphene.String)

    def resolve_payments(self, info):
        user = info.context.user
        if not user.is_authenticated:
            return []
        return Payment.objects.filter(user=user).order_by('-created_at')

    def resolve_payment(self, info, reference):
        user = info.context.user
        if not user.is_authenticated:
            return None
        try:
            return Payment.objects.get(reference=reference, user=user)
        except Payment.DoesNotExist:
            return None

    def resolve_premium_tiers(self, info):
        return PremiumTier.objects.filter(is_active=True)

    def resolve_user_subscription(self, info):
        user = info.context.user
        if not user.is_authenticated:
            return None
        try:
            return PremiumSubscription.objects.get(user=user, status='active')
        except PremiumSubscription.DoesNotExist:
            return None

    def resolve_coin_packages(self, info):
        return ['small', 'medium', 'large']
