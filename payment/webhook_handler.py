import logging
from decimal import Decimal
from datetime import timedelta
from typing import Any, Dict

from django.contrib.auth.models import User
from django.db import transaction
from django.utils import timezone

from common.services import NotificationService, PaymentService
from common.utils import CacheManager
from payment.models import (
    Payment,
    PaymentWebhook,
    PremiumSubscription,
    handle_coin_purchase,
)

logger = logging.getLogger(__name__)


class PaymentWebhookHandler:
    """Handle payment webhook events from Paystack"""

    @staticmethod
    def handle_webhook(
        event_type: str, data: Dict[Any, Any], signature: str | None = None
    ):
        """Process webhook event"""
        try:
            reference = (
                data.get("reference")
                or data.get("subscription_code")
                or data.get("invoice", {}).get("reference")
                or data.get("id")
                or "unknown"
            )

            PaymentWebhook.objects.create(
                event_type=event_type,
                paystack_reference=str(reference),
                signature=signature or "missing",
                payload=data,
            )

            # Route event type
            if event_type == "charge.success":
                PaymentWebhookHandler._handle_charge_success(data)
            elif event_type == "subscription.create":
                PaymentWebhookHandler._handle_subscription_create(data)
            elif event_type == "subscription.disable":
                PaymentWebhookHandler._handle_subscription_disable(data)
            elif event_type == "invoice.payment_failed":
                PaymentWebhookHandler._handle_payment_failed(data)

        except Exception as e:
            logger.error(f"Webhook processing error: {e}", exc_info=True)
            raise

    @staticmethod
    def _handle_charge_success(data: Dict[Any, Any]):
        """Handle successful payment from Paystack"""
        with transaction.atomic():
            metadata = data.get("metadata") or {}
            if not isinstance(metadata, dict):
                metadata = {}

            paystack_reference = data.get("reference")
            customer_email = (data.get("customer") or {}).get("email")
            amount_kobo = Decimal(data.get("amount", 0))
            amount = (amount_kobo / Decimal("100")).quantize(Decimal("0.01"))

            user = None
            user_id = metadata.get("user_id")
            if user_id:
                user = User.objects.filter(id=user_id).first()

            if not user and customer_email:
                user = User.objects.filter(email__iexact=customer_email).first()

            if not user:
                existing_payment = Payment.objects.filter(
                    paystack_reference=paystack_reference
                ).first()
                if existing_payment:
                    user = existing_payment.user

            if not user:
                logger.error(
                    f"No user found for {customer_email} / ref {paystack_reference}"
                )
                return

            purchase_type = "subscription"
            if metadata.get("purchase_type") == "coin_purchase" or metadata.get(
                "coin_package_id"
            ):
                purchase_type = "coin_purchase"

            payment_method = metadata.get("payment_method", "card")
            subscription = getattr(user, "premium_subscription", None)

            payment, created = Payment.objects.get_or_create(
                paystack_reference=paystack_reference,
                defaults={
                    "user": user,
                    "email": customer_email,
                    "amount": amount,
                    "payment_method": payment_method,
                    "payment_type": purchase_type,
                    "status": "completed",
                    "metadata": metadata,
                    "provider_response": data,
                    "subscription": subscription,
                    "completed_at": timezone.now(),
                },
            )

            if not created:
                payment.status = "completed"
                payment.email = customer_email or payment.email
                payment.amount = amount
                payment.payment_method = payment_method
                payment.payment_type = purchase_type
                payment.provider_response = data
                payment.metadata = {**(payment.metadata or {}), **metadata}
                payment.completed_at = timezone.now()
                payment.save()

            if purchase_type == "subscription":
                PaymentService.activate_premium_features(user)
                CacheManager.invalidate_cache("premium", user.id)
                CacheManager.invalidate_cache("profile:stats", user.id)

                if "subscription_code" in data:
                    PaymentWebhookHandler._process_subscription_payment(user, data)
            else:
                try:
                    handle_coin_purchase(payment)
                except Exception as e:
                    logger.error(f"Failed processing coin purchase: {e}", exc_info=True)

                CacheManager.invalidate_cache("profile:stats", user.id)
                NotificationService.create_notification(
                    user=user,
                    type="payment_success",
                    title="Coins credited",
                    message="Your coin purchase was successful.",
                )

    @staticmethod
    def _handle_subscription_create(data: Dict[Any, Any]):
        """Handle new subscription creation"""
        customer_email = (data.get("customer") or {}).get("email")
        user = User.objects.filter(email__iexact=customer_email).first()
        if not user:
            logger.error(f"User not found for subscription create: {customer_email}")
            return

        sub_code = data.get("subscription_code")
        if hasattr(user, "premium_subscription"):
            sub = user.premium_subscription
            sub.paystack_subscription_code = sub_code
            sub.status = "active"
            sub.save()

            PaymentService.activate_premium_features(user)
            CacheManager.invalidate_cache("premium", user.id)
            CacheManager.invalidate_cache("profile:stats", user.id)
            NotificationService.create_notification(
                user=user,
                type="payment_success",
                title="Premium Activated!",
                message="Welcome to Premium! Your subscription is now active.",
            )

    @staticmethod
    def _handle_subscription_disable(data: Dict[Any, Any]):
        """Handle subscription cancellation/disable"""
        customer_email = (data.get("customer") or {}).get("email")
        user = User.objects.filter(email__iexact=customer_email).first()
        if not user:
            logger.error(f"User not found for subscription disable: {customer_email}")
            return

        if hasattr(user, "premium_subscription"):
            sub = user.premium_subscription
            sub.status = "cancelled"
            sub.save()

            profile = getattr(user, "profile", None)
            if profile:
                profile.boosts_remaining = 0
                profile.super_likes_remaining = max(profile.super_likes_remaining, 0)
                profile.save(
                    update_fields=["boosts_remaining", "super_likes_remaining"]
                )

            CacheManager.invalidate_cache("premium", user.id)
            CacheManager.invalidate_cache("profile:stats", user.id)
            NotificationService.create_notification(
                user=user,
                type="premium_expired",
                title="Subscription Cancelled",
                message="Your premium subscription has been cancelled.",
            )

    @staticmethod
    def _handle_payment_failed(data: Dict[Any, Any]):
        """Handle failed subscription payment"""
        customer_email = (data.get("customer") or {}).get("email")
        user = User.objects.filter(email__iexact=customer_email).first()
        if not user:
            logger.error(f"User not found for payment failed: {customer_email}")
            return

        if hasattr(user, "premium_subscription"):
            sub = user.premium_subscription
            sub.status = "failed"
            sub.save()

            CacheManager.invalidate_cache("premium", user.id)
            NotificationService.create_notification(
                user=user,
                type="payment_failed",
                title="Payment Failed",
                message="Your premium payment could not be processed.",
            )

    @staticmethod
    def _process_subscription_payment(user: User, data: Dict[Any, Any]):
        """Process and extend subscription"""
        sub_code = data.get("subscription_code")
        if not sub_code:
            return

        try:
            sub = user.premium_subscription
        except PremiumSubscription.DoesNotExist:
            logger.error(f"Subscription not found for user: {user.email}")
            return

        if sub.paystack_subscription_code == sub_code:
            sub.end_date = timezone.now() + (
                timedelta(days=30)
                if sub.billing_cycle == "monthly"
                else timedelta(days=365)
            )
            sub.status = "active"
            sub.save()

            PaymentService.activate_premium_features(user)
            CacheManager.invalidate_cache("premium", user.id)
            CacheManager.invalidate_cache("profile:stats", user.id)
            NotificationService.create_notification(
                user=user,
                type="payment_success",
                title="Subscription Renewed",
                message="Your premium subscription has been renewed successfully!",
            )
