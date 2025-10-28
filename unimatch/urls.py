from django.urls import include, path

urlpatterns = [
    path("", include("rest_framework.urls", namespace="rest_framework")),
    path("auth/", include("authentication.urls")),
    path("profile/", include("profiles.urls")),
    path("account/", include("accounts.urls")),
    path("payment/", include("payment.urls")),
]
