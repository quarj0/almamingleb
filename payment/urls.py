from django.urls import path
from .views import PaymentAPIView
from .views_webhook import PaystackWebhookView

urlpatterns = [
    path("", PaymentAPIView.as_view(), name="payment"),
    path("webhook/paystack/", PaystackWebhookView.as_view(), name="paystack_webhook"),
]
