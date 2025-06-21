# payment/mutations.py
import graphene
from graphene import Mutation, String, Boolean, Field
from django.conf import settings
from django.utils import timezone
from datetime import timedelta
import uuid
import requests
import logging
from .models import Payment
from .schema import PaymentType, PremiumSubscriptionType, PaymentInput, SubscriptionPaymentInput, CoinPurchaseInput
from accounts.models import PremiumTier, PremiumSubscription

logger = logging.getLogger(__name__)


class MTNMoMoAPI:
    def __init__(self):
        self.base_url = settings.MTN_MOMO_BASE_URL
        self.subscription_key = settings.MTN_MOMO_SUBSCRIPTION_KEY
        self.user_id = settings.MTN_MOMO_USER_ID
        self.api_key = settings.MTN_MOMO_API_KEY
        # 'sandbox' or 'production'
        self.target_environment = settings.MTN_MOMO_TARGET_ENVIRONMENT

    def get_access_token(self):
        """Get access token for MTN MoMo API"""
        url = f"{self.base_url}/collection/token/"
        headers = {
            'Cache-Control': 'no-cache',
            'Ocp-Apim-Subscription-Key': self.subscription_key,
            'Authorization': f'Basic {self.api_key}'
        }

        try:
            response = requests.post(url, headers=headers)
            if response.status_code == 200:
                return response.json().get('access_token')
            else:
                logger.error(
                    f"Failed to get MTN MoMo access token: {response.text}")
                return None
        except Exception as e:
            logger.error(f"Error getting MTN MoMo access token: {str(e)}")
            return None

    def request_to_pay(self, amount, phone_number, external_id, payer_message="Payment", payee_note="Payment"):
        """Initiate payment request"""
        access_token = self.get_access_token()
        if not access_token:
            return None

        url = f"{self.base_url}/collection/v1_0/requesttopay"
        headers = {
            'Authorization': f'Bearer {access_token}',
            'X-Reference-Id': external_id,
            'X-Target-Environment': self.target_environment,
            'Ocp-Apim-Subscription-Key': self.subscription_key,
            'Content-Type': 'application/json'
        }

        payload = {
            "amount": str(amount),
            "currency": "GHS",  
            "externalId": external_id,
            "payer": {
                "partyIdType": "MSISDN",
                "partyId": phone_number
            },
            "payerMessage": payer_message,
            "payeeNote": payee_note
        }

        try:
            response = requests.post(url, json=payload, headers=headers)
            if response.status_code == 202:
                return {"status": "success", "reference_id": external_id}
            else:
                logger.error(
                    f"MTN MoMo payment request failed: {response.text}")
                return {"status": "failed", "error": response.text}
        except Exception as e:
            logger.error(f"Error initiating MTN MoMo payment: {str(e)}")
            return {"status": "failed", "error": str(e)}

    def get_payment_status(self, reference_id):
        """Check payment status"""
        access_token = self.get_access_token()
        if not access_token:
            return None

        url = f"{self.base_url}/collection/v1_0/requesttopay/{reference_id}"
        headers = {
            'Authorization': f'Bearer {access_token}',
            'X-Target-Environment': self.target_environment,
            'Ocp-Apim-Subscription-Key': self.subscription_key
        }

        try:
            response = requests.get(url, headers=headers)
            if response.status_code == 200:
                return response.json()
            else:
                logger.error(f"Failed to get payment status: {response.text}")
                return None
        except Exception as e:
            logger.error(f"Error checking payment status: {str(e)}")
            return None


# Coin packages configuration
COIN_PACKAGES = {
    'small': {'coins': 100, 'price': 5.00},
    'medium': {'coins': 500, 'price': 20.00},
    'large': {'coins': 1000, 'price': 35.00}
}


class InitiatePayment(Mutation):
    class Arguments:
        input = PaymentInput(required=True)

    success = Boolean()
    message = String()
    payment = Field(PaymentType)
    payment_url = String()

    def mutate(self, info, input):
        user = info.context.user
        if not user.is_authenticated:
            return InitiatePayment(success=False, message="Authentication required")

        try:
            # Create payment record
            reference = str(uuid.uuid4())
            payment = Payment.objects.create(
                user=user,
                amount=input.amount,
                reference=reference,
                status='initiated',
                payment_method=input.payment_method
            )

            # Initialize MTN MoMo API
            momo_api = MTNMoMoAPI()

            # Request payment
            result = momo_api.request_to_pay(
                amount=float(input.amount),
                phone_number=input.phone_number,
                external_id=reference,
                payer_message="UniMatch Payment",
                payee_note=f"Payment for user {user.username}"
            )

            if result and result['status'] == 'success':
                payment.status = 'pending'
                payment.transaction_id = result['reference_id']
                payment.save()

                return InitiatePayment(
                    success=True,
                    message="Payment initiated successfully. Please complete the payment on your phone.",
                    payment=payment,
                    payment_url=None 
                )
            else:
                payment.status = 'failed'
                payment.save()
                return InitiatePayment(
                    success=False,
                    message=f"Payment initiation failed: {result.get('error', 'Unknown error')}",
                    payment=payment
                )

        except Exception as e:
            return InitiatePayment(success=False, message=f"Error: {str(e)}")


class PurchaseCoins(Mutation):
    class Arguments:
        input = CoinPurchaseInput(required=True)

    success = Boolean()
    message = String()
    payment = Field(PaymentType)
    coins_purchased = graphene.Int()

    def mutate(self, info, input):
        user = info.context.user
        if not user.is_authenticated:
            return PurchaseCoins(success=False, message="Authentication required")

        try:
            # Validate coin package
            if input.coin_package not in COIN_PACKAGES:
                return PurchaseCoins(success=False, message="Invalid coin package")

            package = COIN_PACKAGES[input.coin_package]
            amount = package['price']
            coins = package['coins']

            # Create payment record
            reference = str(uuid.uuid4())
            payment = Payment.objects.create(
                user=user,
                amount=amount,
                reference=reference,
                status='initiated',
                payment_method=input.payment_method,
                payment_type='coin_purchase',
                metadata={'coin_package': input.coin_package, 'coins': coins}
            )

            # Initialize MTN MoMo API
            momo_api = MTNMoMoAPI()

            # Request payment
            result = momo_api.request_to_pay(
                amount=amount,
                phone_number=input.phone_number,
                external_id=reference,
                payer_message=f"Coin Purchase - {input.coin_package.title()}",
                payee_note=f"Coin purchase for user {user.username}"
            )

            if result and result['status'] == 'success':
                payment.status = 'pending'
                payment.transaction_id = result['reference_id']
                payment.save()

                return PurchaseCoins(
                    success=True,
                    message="Coin purchase initiated. Please complete payment on your phone.",
                    payment=payment,
                    coins_purchased=coins
                )
            else:
                payment.status = 'failed'
                payment.save()
                return PurchaseCoins(
                    success=False,
                    message=f"Payment failed: {result.get('error', 'Unknown error')}"
                )

        except Exception as e:
            return PurchaseCoins(success=False, message=f"Error: {str(e)}")


class PurchaseSubscription(Mutation):
    class Arguments:
        input = SubscriptionPaymentInput(required=True)

    success = Boolean()
    message = String()
    payment = Field(PaymentType)
    subscription = Field(PremiumSubscriptionType)

    def mutate(self, info, input):
        user = info.context.user
        if not user.is_authenticated:
            return PurchaseSubscription(success=False, message="Authentication required")

        try:
            # Get premium tier
            tier = PremiumTier.objects.get(id=input.tier_id)

            # Calculate amount based on billing cycle
            if input.billing_cycle == 'monthly':
                amount = tier.monthly_price
                duration_days = 30
            elif input.billing_cycle == 'annual':
                amount = tier.annual_price
                duration_days = 365
            else:
                return PurchaseSubscription(success=False, message="Invalid billing cycle")

            # Create payment record
            reference = str(uuid.uuid4())
            payment = Payment.objects.create(
                user=user,
                amount=amount,
                reference=reference,
                status='initiated',
                payment_method=input.payment_method,
                payment_type='subscription',
                metadata={
                    'tier_id': input.tier_id,
                    'billing_cycle': input.billing_cycle,
                    'duration_days': duration_days
                }
            )

            # Initialize MTN MoMo API
            momo_api = MTNMoMoAPI()

            # Request payment
            result = momo_api.request_to_pay(
                amount=float(amount),
                phone_number=input.phone_number,
                external_id=reference,
                payer_message=f"Premium Subscription - {tier.name}",
                payee_note=f"Subscription for user {user.username}"
            )

            if result and result['status'] == 'success':
                payment.status = 'pending'
                payment.transaction_id = result['reference_id']
                payment.save()

                return PurchaseSubscription(
                    success=True,
                    message="Subscription payment initiated. Complete payment on your phone.",
                    payment=payment
                )
            else:
                payment.status = 'failed'
                payment.save()
                return PurchaseSubscription(
                    success=False,
                    message=f"Payment failed: {result.get('error', 'Unknown error')}"
                )

        except PremiumTier.DoesNotExist:
            return PurchaseSubscription(success=False, message="Premium tier not found")
        except Exception as e:
            return PurchaseSubscription(success=False, message=f"Error: {str(e)}")


class CheckPaymentStatus(Mutation):
    class Arguments:
        reference = String(required=True)

    success = Boolean()
    message = String()
    payment = Field(PaymentType)

    def mutate(self, info, reference):
        user = info.context.user
        if not user.is_authenticated:
            return CheckPaymentStatus(success=False, message="Authentication required")

        try:
            payment = Payment.objects.get(reference=reference, user=user)

            if payment.status == 'completed':
                return CheckPaymentStatus(
                    success=True,
                    message="Payment completed",
                    payment=payment
                )

            if payment.status == 'failed':
                return CheckPaymentStatus(
                    success=False,
                    message="Payment failed",
                    payment=payment
                )

            # Check with MTN MoMo API
            momo_api = MTNMoMoAPI()
            status_result = momo_api.get_payment_status(payment.transaction_id)

            if status_result:
                if status_result.get('status') == 'SUCCESSFUL':
                    payment.status = 'completed'
                    payment.save()

                    # Process the payment based on type
                    if payment.payment_type == 'coin_purchase':
                        # Add coins to user profile
                        coins = payment.metadata.get('coins', 0)
                        user.profile.usercoins += coins
                        user.profile.save()

                    elif payment.payment_type == 'subscription':
                        # Create or update subscription
                        tier = PremiumTier.objects.get(
                            id=payment.metadata['tier_id'])
                        duration_days = payment.metadata['duration_days']

                        subscription, created = PremiumSubscription.objects.update_or_create(
                            user=user,
                            defaults={
                                'tier': tier,
                                'billing_cycle': payment.metadata['billing_cycle'],
                                'status': 'active',
                                'start_date': timezone.now(),
                                'end_date': timezone.now() + timedelta(days=duration_days),
                                'auto_renew': True
                            }
                        )

                    return CheckPaymentStatus(
                        success=True,
                        message="Payment completed successfully",
                        payment=payment
                    )

                elif status_result.get('status') == 'FAILED':
                    payment.status = 'failed'
                    payment.save()
                    return CheckPaymentStatus(
                        success=False,
                        message="Payment failed",
                        payment=payment
                    )

            # Still pending
            return CheckPaymentStatus(
                success=True,
                message="Payment is still pending",
                payment=payment
            )

        except Payment.DoesNotExist:
            return CheckPaymentStatus(success=False, message="Payment not found")
        except Exception as e:
            return CheckPaymentStatus(success=False, message=f"Error: {str(e)}")


class PaymentMutation(graphene.ObjectType):
    initiate_payment = InitiatePayment.Field()
    purchase_coins = PurchaseCoins.Field()
    purchase_subscription = PurchaseSubscription.Field()
    check_payment_status = CheckPaymentStatus.Field()
