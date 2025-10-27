from django.urls import path, include

urlpatterns = [
    path("", include("rest_framework.urls", namespace="rest_framework")),
    path("account/", include("accounts.urls")),
    path("payment/", include("payment.urls")),
]
