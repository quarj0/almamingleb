from django.urls import path
from .views import (
    PaymentAPIView,
    CoinPackageListView,
    InitiateCoinPurchaseView,
    CoinTransactionListView,
    SpendCoinsView,
)
from .views_webhook import PaystackWebhookView

urlpatterns = [
    path("", PaymentAPIView.as_view(), name="payment"),
    path("webhook/paystack/", PaystackWebhookView.as_view(), name="paystack_webhook"),
    path("coin-packages/", CoinPackageListView.as_view(), name="coin_packages"),
    path("coin-purchase/", InitiateCoinPurchaseView.as_view(), name="coin_purchase"),
    path(
        "coin-transactions/",
        CoinTransactionListView.as_view(),
        name="coin_transactions",
    ),
    path("coin-spend/", SpendCoinsView.as_view(), name="coin_spend"),
]
