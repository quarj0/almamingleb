from django.urls import path
from .views import initiate_payment, payment_webhook

urlpatterns = [
    path("payment/initiate/", initiate_payment, name="initiate_payment"),
    path("payment/webhook/", payment_webhook, name="payment_webhook"),
]
