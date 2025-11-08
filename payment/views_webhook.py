import hmac
import hashlib
import logging
from django.conf import settings
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny
from .webhook_handler import PaymentWebhookHandler

logger = logging.getLogger(__name__)


class PaystackWebhookView(APIView):
    """
    Handles Paystack webhooks for charge.success, subscription events, etc.
    """

    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        paystack_signature = request.headers.get("x-paystack-signature")

        if not self._verify_signature(request.body, paystack_signature):
            logger.warning("⚠️ Paystack webhook signature invalid.")
            return Response(
                {"error": "Invalid signature"},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        try:
            event_type = request.data.get("event")
            data = request.data.get("data", {}) or {}

            if event_type in ("ping", "test.webhook"):
                logger.info("Received Paystack test webhook ping.")
                return Response({"status": "ok"}, status=status.HTTP_200_OK)

            if not event_type:
                logger.warning("Webhook received without event type.")
                return Response(
                    {"error": "Missing event type"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            logger.info(f"💳 Paystack Webhook: {event_type}")

            PaymentWebhookHandler.handle_webhook(
                event_type=event_type,
                data=data,
                signature=paystack_signature,
            )

            return Response({"status": "success"}, status=status.HTTP_200_OK)

        except Exception as e:
            logger.error(f"Paystack webhook error: {e}", exc_info=True)
            return Response(
                {"error": "Internal server error"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def _verify_signature(self, payload: bytes, signature: str) -> bool:
        """Verify Paystack webhook signature using SHA512 HMAC"""
        if not signature:
            logger.warning("No signature found in Paystack webhook header.")
            return False

        secret_key = getattr(settings, "PAYSTACK_SECRET_KEY", "")
        if not secret_key:
            logger.error("Missing PAYSTACK_SECRET_KEY in settings.")
            return False

        try:
            secret = secret_key.encode("utf-8")
            computed_hash = hmac.new(secret, payload, hashlib.sha512).hexdigest()
            return hmac.compare_digest(computed_hash, signature)
        except Exception as e:
            logger.error(f"Signature verification error: {e}")
            return False
