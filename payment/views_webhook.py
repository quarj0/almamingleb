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
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        # Verify webhook signature
        paystack_signature = request.headers.get("x-paystack-signature")
        if not self._verify_signature(request.body, paystack_signature):
            return Response(
                {"error": "Invalid signature"}, status=status.HTTP_401_UNAUTHORIZED
            )

        try:
            # Process webhook
            event_type = request.data.get("event")
            data = request.data.get("data", {})

            PaymentWebhookHandler.handle_webhook(
                event_type=event_type,
                data=data,
                signature=paystack_signature,
            )
            return Response({"status": "success"})

        except Exception as e:
            logger.error(f"Webhook processing error: {str(e)}", exc_info=True)
            return Response(
                {"error": "Internal server error"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def _verify_signature(self, payload: bytes, signature: str) -> bool:
        """Verify Paystack webhook signature"""
        if not signature:
            return False

        secret = settings.PAYSTACK_SECRET_KEY.encode("utf-8")
        computed = hmac.new(secret, payload, hashlib.sha512).hexdigest()

        return hmac.compare_digest(computed, signature)
