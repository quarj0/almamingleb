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

            # Process based on event type
            if event_type == "charge.success":
                PaymentWebhookHandler._handle_charge_success(data)
            elif event_type == "subscription.create":
                PaymentWebhookHandler._handle_subscription_create(data)
            elif event_type == "subscription.disable":
                PaymentWebhookHandler._handle_subscription_disable(data)
            elif event_type == "invoice.payment_failed":
                PaymentWebhookHandler._handle_payment_failed(data)

        except Exception as e:
            logger.error(f"Webhook processing error: {str(e)}", exc_info=True)
            raise

    @staticmethod
    def _handle_charge_success(data: Dict[Any, Any]):
        """Handle successful payment"""
        with transaction.atomic():
            # Extract customer email and metadata
            customer_email = data.get("customer", {}).get("email")
            metadata = data.get("metadata") or {}
            amount_kobo = Decimal(data.get("amount", 0))
            amount = (amount_kobo / Decimal("100")).quantize(Decimal("0.01"))
            paystack_reference = data.get("reference")

            # Find user
            try:
                user = User.objects.get(email=customer_email)
            except User.DoesNotExist:
                logger.error(f"User not found for email: {customer_email}")
                return

            payment_method = metadata.get("payment_method", "card")
            subscription = getattr(user, "premium_subscription", None)

            # Determine purchase type
            purchase_type = "subscription"
            if metadata.get("coin_package_id") or metadata.get("purchase_type") == "coin_purchase":
                purchase_type = "coin_purchase"

            payment = (
                Payment.objects.filter(paystack_reference=paystack_reference)
                .order_by("-created_at")
                .first()
            )

            existing_metadata = {}
            if payment and isinstance(payment.metadata, dict):
                existing_metadata = payment.metadata

            merged_metadata = {**existing_metadata, **metadata}

            defaults = {
                "amount": amount,
                "payment_method": payment_method,
                "payment_type": purchase_type,
                "status": "completed",
                "metadata": merged_metadata,
                "provider_response": data,
                "subscription": subscription,
            }

            if payment:
                for field, value in defaults.items():
                    setattr(payment, field, value)
                payment.completed_at = timezone.now()
                payment.save()
            else:
                payment = Payment.objects.create(
                    user=user,
                    paystack_reference=paystack_reference,
                    completed_at=timezone.now(),
                    **defaults,
                )

            # Route effects by purchase type
            if purchase_type == "subscription":
                PaymentService.activate_premium_features(user)
                CacheManager.invalidate_cache("premium", user.id)
                CacheManager.invalidate_cache("profile:stats", user.id)

                # Process subscription if applicable
                if "subscription_code" in data:
                    PaymentWebhookHandler._process_subscription_payment(user, data)
            else:
                # Coin purchase: credit coins via handler
                try:
                    if not payment:
                        logger.error("Payment record missing for coin purchase credit")
                    else:
                        handle_coin_purchase(payment)
                except Exception as e:
                    logger.error("Failed processing coin purchase: %s", e, exc_info=True)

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
        customer_email = data.get("customer", {}).get("email")
        try:
            user = User.objects.get(email=customer_email)
            subscription_code = data.get("subscription_code")

            # Update subscription with Paystack details
            if hasattr(user, "premium_subscription"):
                sub = user.premium_subscription
                sub.paystack_subscription_code = subscription_code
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

        except User.DoesNotExist:
            logger.error(f"User not found for subscription create: {customer_email}")

    @staticmethod
    def _handle_subscription_disable(data: Dict[Any, Any]):
        """Handle subscription cancellation/disable"""
        customer_email = data.get("customer", {}).get("email")
        try:
            user = User.objects.get(email=customer_email)

            # Mark subscription as cancelled
            if hasattr(user, "premium_subscription"):
                sub = user.premium_subscription
                sub.status = "cancelled"
                sub.save()

                profile = getattr(user, "profile", None)
                if profile:
                    profile.boosts_remaining = 0
                    profile.super_likes_remaining = max(
                        profile.super_likes_remaining, 0
                    )
                    profile.save(
                        update_fields=["boosts_remaining", "super_likes_remaining"]
                    )

                CacheManager.invalidate_cache("premium", user.id)
                CacheManager.invalidate_cache("profile:stats", user.id)
                NotificationService.create_notification(
                    user=user,
                    type="premium_expired",
                    title="Subscription Cancelled",
                    message="Your premium subscription has been cancelled. You'll have access until the end of this billing period.",
                )

        except User.DoesNotExist:
            logger.error(f"User not found for subscription disable: {customer_email}")

    @staticmethod
    def _handle_payment_failed(data: Dict[Any, Any]):
        """Handle failed subscription payment"""
        customer_email = data.get("customer", {}).get("email")
        try:
            user = User.objects.get(email=customer_email)

            # Mark subscription as failed
            if hasattr(user, "premium_subscription"):
                sub = user.premium_subscription
                sub.status = "failed"
                sub.save()

                CacheManager.invalidate_cache("premium", user.id)
                NotificationService.create_notification(
                    user=user,
                    type="payment_failed",
                    title="Payment Failed",
                    message="We couldn't process your subscription payment. Please update your payment method to keep premium benefits.",
                )

        except User.DoesNotExist:
            logger.error(f"User not found for payment failed: {customer_email}")

    @staticmethod
    def _process_subscription_payment(user: User, data: Dict[Any, Any]):
        """Process subscription payment and extend subscription"""
        subscription_code = data.get("subscription_code")
        if not subscription_code:
            return

        try:
            subscription = user.premium_subscription
            if (
                subscription
                and subscription.paystack_subscription_code == subscription_code
            ):
                # Extend subscription
                if subscription.billing_cycle == "monthly":
                    subscription.end_date = timezone.now() + timedelta(days=30)
                else:
                    subscription.end_date = timezone.now() + timedelta(days=365)

                subscription.status = "active"
                subscription.save()

                PaymentService.activate_premium_features(user)
                CacheManager.invalidate_cache("premium", user.id)
                CacheManager.invalidate_cache("profile:stats", user.id)
                NotificationService.create_notification(
                    user=user,
                    type="payment_success",
                    title="Subscription Renewed",
                    message="Your premium subscription has been renewed successfully!",
                )

        except PremiumSubscription.DoesNotExist:
            logger.error(f"Subscription not found for user: {user.email}")
