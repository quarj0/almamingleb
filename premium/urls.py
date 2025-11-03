from django.urls import path

from premium.views import PremiumAPIView

urlpatterns = [
    path("", PremiumAPIView.as_view(), name="premium-get"),
    path(
        "subscribe/",
        PremiumAPIView.as_view(),
        {"action": "subscribe"},
        name="premium-subscribe",
    ),
    path(
        "confirm/",
        PremiumAPIView.as_view(),
        {"action": "confirm"},
        name="premium-confirm",
    ),
    path(
        "cancel/",
        PremiumAPIView.as_view(),
        {"action": "cancel"},
        name="premium-cancel",
    ),
    path(
        "boost/",
        PremiumAPIView.as_view(),
        {"action": "boost"},
        name="premium-boost",
    ),
]
