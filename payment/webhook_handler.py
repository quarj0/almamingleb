import logging
from typing import Dict, Any
from django.utils import timezone
from django.contrib.auth.models import User
from django.db import transaction
from payment.models import Payment, PaymentWebhook, PremiumSubscription
from notifications.models import Notification

logger = logging.getLogger(__name__)


class PaymentWebhookHandler:
    """Handle payment webhook events from Paystack"""

    @staticmethod
    def handle_webhook(event_type: str, data: Dict[Any, Any]):
        """Process webhook event"""
        try:
            # Save webhook event
            PaymentWebhook.objects.create(event_type=event_type, payload=data)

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
            metadata = data.get("metadata", {})
            amount = data.get("amount", 0) / 100  # Convert from kobo to cedis

            # Find user
            try:
                user = User.objects.get(email=customer_email)
            except User.DoesNotExist:
                logger.error(f"User not found for email: {customer_email}")
                return

            # Create payment record
            Payment.objects.create(
                user=user,
                amount=amount,
                payment_method=metadata.get("payment_method", "card"),
                status="success",
                reference=data.get("reference"),
                metadata=metadata,
            )

            # Process subscription if applicable
            if "subscription_code" in data:
                PaymentWebhookHandler._process_subscription_payment(user, data)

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

                # Notify user
                Notification.objects.create(
                    user=user,
                    title="Premium Activated!",
                    message="Welcome to Premium! Your subscription has been activated successfully.",
                    notification_type="subscription",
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

                # Notify user
                Notification.objects.create(
                    user=user,
                    title="Subscription Cancelled",
                    message="Your premium subscription has been cancelled. You'll have access until the end of your current billing period.",
                    notification_type="subscription",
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

                # Notify user
                Notification.objects.create(
                    user=user,
                    title="Payment Failed",
                    message="We couldn't process your subscription payment. Please update your payment method to continue your premium features.",
                    notification_type="payment",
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
                    subscription.end_date = timezone.now() + timezone.timedelta(days=30)
                else:
                    subscription.end_date = timezone.now() + timezone.timedelta(
                        days=365
                    )

                subscription.status = "active"
                subscription.save()

                # Notify user
                Notification.objects.create(
                    user=user,
                    title="Subscription Renewed",
                    message="Your premium subscription has been renewed successfully!",
                    notification_type="subscription",
                )

        except PremiumSubscription.DoesNotExist:
            logger.error(f"Subscription not found for user: {user.email}")
