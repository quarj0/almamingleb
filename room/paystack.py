import hashlib
import hmac

import requests
from django.conf import settings

PAYSTACK_URL = "https://api.paystack.co/transaction/initialize"
PRICES = {"plus": 2900, "premium": 5900}


def signature_ok(body: bytes, signature: str) -> bool:
    secret = getattr(settings, "PAYSTACK_SECRET_KEY", "") or ""
    if not secret or not signature:
        return False
    digest = hmac.new(secret.encode("utf-8"), body, hashlib.sha512).hexdigest()
    return hmac.compare_digest(digest, signature)


def initialize_transaction(*, email, amount, reference, callback_url, metadata):
    secret = getattr(settings, "PAYSTACK_SECRET_KEY", "") or ""
    if not secret:
        return {"ok": False, "error": "Paystack is not configured."}
    response = requests.post(
        PAYSTACK_URL,
        json={
            "email": email,
            "amount": amount,
            "currency": "GHS",
            "reference": reference,
            "callback_url": callback_url,
            "channels": ["mobile_money", "card"],
            "metadata": metadata,
        },
        headers={"Authorization": f"Bearer {secret}"},
        timeout=20,
    )
    try:
        payload = response.json()
    except ValueError:
        payload = {}
    if response.status_code >= 400 or not payload.get("status"):
        message = payload.get("message") or "Paystack did not start the payment."
        return {"ok": False, "error": message}
    data = payload.get("data") or {}
    return {"ok": True, "authorization_url": data.get("authorization_url"), "access_code": data.get("access_code")}
