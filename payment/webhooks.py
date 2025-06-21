# payment/webhooks.py
import json
import hmac
import hashlib
import logging
from django.http import JsonResponse, HttpResponseBadRequest
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.conf import settings
from django.utils.decorators import method_decorator
from django.views import View
from .models import Payment, PaymentWebhook
from accounts.models import UserProfile, PremiumTier, PremiumSubscription
from django.utils import timezone
from datetime import timedelta

logger = logging.getLogger('payment')


@method_decorator(csrf_exempt, name='dispatch')
class MTNMoMoWebhookView(View):
    """Handle MTN Mobile Money webhooks"""

    def post(self, request):
        try:
            # Get the payload
            payload = request.body

            # Verify webhook signature if provided
            signature = request.headers.get('X-MTN-Signature')
            if signature and not self.verify_signature(payload, signature):
                logger.warning("Invalid MTN MoMo webhook signature")
                return HttpResponseBadRequest("Invalid signature")

            # Parse the payload
            data = json.loads(payload)

            # Store webhook event
            webhook = PaymentWebhook.objects.create(
                provider='mtn_momo',
                event_type=data.get('eventType', 'unknown'),
                reference_id=data.get('referenceId', ''),
                payload=data
            )

            # Process the webhook
            self.process_webhook(webhook, data)

            return JsonResponse({'status': 'success'})

        except Exception as e:
            logger.error(f"MTN MoMo webhook error: {str(e)}")
            return HttpResponseBadRequest(f"Error: {str(e)}")

    def verify_signature(self, payload, signature):
        """Verify webhook signature"""
        secret = settings.PAYMENT_WEBHOOK_SECRET.encode('utf-8')
        expected_signature = hmac.new(
            secret, payload, hashlib.sha256).hexdigest()
        return hmac.compare_digest(signature, expected_signature)

    def process_webhook(self, webhook, data):
        """Process the webhook data"""
        try:
            reference_id = data.get('referenceId')
            status = data.get('status')

            if not reference_id:
                logger.warning("No reference ID in webhook data")
                return

            # Find the payment
            try:
                payment = Payment.objects.get(reference=reference_id)
                webhook.payment = payment
                webhook.save()
            except Payment.DoesNotExist:
                logger.warning(
                    f"Payment not found for reference: {reference_id}")
                return

            # Update payment status
            if status == 'SUCCESSFUL':
                payment.status = 'completed'
                payment.provider_response = data
                payment.save()

                # Process the successful payment
                self.process_successful_payment(payment)

            elif status == 'FAILED':
                payment.status = 'failed'
                payment.provider_response = data
                payment.save()

            elif status == 'PENDING':
                payment.status = 'pending'
                payment.provider_response = data
                payment.save()

            webhook.processed = True
            webhook.save()

            logger.info(
                f"Processed webhook for payment {payment.reference}: {status}")

        except Exception as e:
            logger.error(f"Error processing webhook: {str(e)}")

    def process_successful_payment(self, payment):
        """Process successful payment based on payment type"""
        try:
            user = payment.user

            if payment.payment_type == 'coin_purchase':
                # Add coins to user profile
                coins = payment.get_metadata('coins', 0)
                user.profile.usercoins += coins
                user.profile.save()
                logger.info(f"Added {coins} coins to user {user.username}")

            elif payment.payment_type == 'subscription':
                # Create or update subscription
                tier_id = payment.get_metadata('tier_id')
                billing_cycle = payment.get_metadata('billing_cycle')
                duration_days = payment.get_metadata('duration_days')

                if tier_id and billing_cycle and duration_days:
                    tier = PremiumTier.objects.get(id=tier_id)

                    subscription, created = PremiumSubscription.objects.update_or_create(
                        user=user,
                        defaults={
                            'tier': tier,
                            'billing_cycle': billing_cycle,
                            'status': 'active',
                            'start_date': timezone.now(),
                            'end_date': timezone.now() + timedelta(days=int(duration_days)),
                            'auto_renew': True,
                            'payment_method': payment.payment_method
                        }
                    )

                    # Update user profile premium status
                    user.profile.is_premium = True
                    user.profile.premium_tier = tier
                    user.profile.save()

                    # Reset daily limits for premium users
                    user.profile.daily_swipes_count = 0
                    user.profile.super_likes_remaining = tier.super_likes_per_day if tier.super_likes_per_day else 5
                    user.profile.boosts_remaining = tier.boosts_per_month if tier.boosts_per_month else 1
                    user.profile.save()

                    logger.info(
                        f"Created/updated subscription for user {user.username}: {tier.name}")

            elif payment.payment_type == 'verification_badge':
                # Grant verification badge
                user.profile.is_verified = True
                user.profile.verification_date = timezone.now()
                user.profile.save()
                logger.info(f"Verified user {user.username}")

            elif payment.payment_type == 'boost':
                # Grant profile boost
                boost_duration = payment.get_metadata(
                    'boost_duration', 30)  # default 30 minutes
                user.profile.boost_end_time = timezone.now(
                ) + timedelta(minutes=int(boost_duration))
                user.profile.save()
                logger.info(
                    f"Boosted profile for user {user.username} for {boost_duration} minutes")

            elif payment.payment_type == 'super_likes':
                # Add super likes
                super_likes = payment.get_metadata('super_likes', 0)
                user.profile.super_likes_remaining += super_likes
                user.profile.save()
                logger.info(
                    f"Added {super_likes} super likes to user {user.username}")

            # Send confirmation notification (you can implement this)
            self.send_payment_confirmation(user, payment)

        except Exception as e:
            logger.error(
                f"Error processing successful payment {payment.reference}: {str(e)}")
            # You might want to retry processing or alert administrators

    def send_payment_confirmation(self, user, payment):
        """Send payment confirmation to user"""
        try:
            # Implement your notification system here
            # This could be email, SMS, push notification, etc.

            if payment.payment_type == 'coin_purchase':
                coins = payment.get_metadata('coins', 0)
                message = f"Your coin purchase of {coins} coins has been completed successfully!"

            elif payment.payment_type == 'subscription':
                tier_name = payment.get_metadata('tier_name', 'Premium')
                message = f"Your {tier_name} subscription has been activated successfully!"

            elif payment.payment_type == 'verification_badge':
                message = "Your profile verification has been completed successfully!"

            elif payment.payment_type == 'boost':
                message = "Your profile boost has been activated successfully!"

            elif payment.payment_type == 'super_likes':
                super_likes = payment.get_metadata('super_likes', 0)
                message = f"Your purchase of {super_likes} super likes has been completed!"

            else:
                message = "Your payment has been completed successfully!"

            # Here you would implement your actual notification sending
            # For example:
            # send_email(user.email, "Payment Confirmation", message)
            # send_push_notification(user, message)

            logger.info(f"Payment confirmation sent to user {user.username}")

        except Exception as e:
            logger.error(f"Error sending payment confirmation: {str(e)}")


@method_decorator(csrf_exempt, name='dispatch')
class VodafoneWebhookView(View):
    """Handle Vodafone Cash webhooks"""

    def post(self, request):
        try:
            payload = request.body
            data = json.loads(payload)

            # Store webhook event
            webhook = PaymentWebhook.objects.create(
                provider='vodafone',
                event_type=data.get('eventType', 'unknown'),
                reference_id=data.get('referenceId', ''),
                payload=data
            )

            # Process similar to MTN MoMo
            self.process_webhook(webhook, data)

            return JsonResponse({'status': 'success'})

        except Exception as e:
            logger.error(f"Vodafone webhook error: {str(e)}")
            return HttpResponseBadRequest(f"Error: {str(e)}")

    def process_webhook(self, webhook, data):
        """Process Vodafone webhook - similar to MTN MoMo"""
        # Implementation similar to MTN MoMo webhook processing
        pass


@method_decorator(csrf_exempt, name='dispatch')
class AirtelTigoWebhookView(View):
    """Handle AirtelTigo Money webhooks"""

    def post(self, request):
        try:
            payload = request.body
            data = json.loads(payload)

            # Store webhook event
            webhook = PaymentWebhook.objects.create(
                provider='airteltigo',
                event_type=data.get('eventType', 'unknown'),
                reference_id=data.get('referenceId', ''),
                payload=data
            )

            # Process similar to MTN MoMo
            self.process_webhook(webhook, data)

            return JsonResponse({'status': 'success'})

        except Exception as e:
            logger.error(f"AirtelTigo webhook error: {str(e)}")
            return HttpResponseBadRequest(f"Error: {str(e)}")

    def process_webhook(self, webhook, data):
        """Process AirtelTigo webhook - similar to MTN MoMo"""
        # Implementation similar to MTN MoMo webhook processing
        pass


@csrf_exempt
@require_http_methods(["GET"])
def webhook_health_check(request):
    """Health check endpoint for webhook monitoring"""
    return JsonResponse({
        'status': 'healthy',
        'timestamp': timezone.now().isoformat(),
        'service': 'payment-webhooks'
    })


# Utility function to handle failed webhook processing
def handle_webhook_failure(webhook, error_message):
    """Handle failed webhook processing"""
    webhook.processed = False
    webhook.error_message = error_message
    webhook.save()

    # Log the error
    logger.error(f"Webhook {webhook.id} failed: {error_message}")

    # You might want to implement retry logic or alert administrators
    # For critical failures, you could send alerts via email/SMS

    # Example: Retry logic (you'd implement this with a task queue like Celery)
    # if webhook.retry_count < 3:
    #     retry_webhook_processing.delay(webhook.id)


# Task for retrying failed webhooks (if using Celery)
# @shared_task
# def retry_webhook_processing(webhook_id):
#     try:
#         webhook = PaymentWebhook.objects.get(id=webhook_id)
#         webhook.retry_count += 1
#         webhook.save()
#
#         # Retry processing based on provider
#         if webhook.provider == 'mtn_momo':
#             view = MTNMoMoWebhookView()
#             view.process_webhook(webhook, webhook.payload)
#         # Add other providers as needed
#
#     except Exception as e:
#         logger.error(f"Retry failed for webhook {webhook_id}: {str(e)}")
