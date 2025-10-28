from django.urls import path

from authentication.views import AuthenticationAPIView, LogoutView

urlpatterns = [
    path(
        "register/",
        AuthenticationAPIView.as_view(),
        {"action": "register"},
        name="auth-register",
    ),
    path(
        "login/",
        AuthenticationAPIView.as_view(),
        {"action": "login"},
        name="auth-login",
    ),
    path(
        "verify/email/",
        AuthenticationAPIView.as_view(),
        {"action": "verify-email"},
        name="auth-verify-email",
    ),
    path(
        "verify-email/",
        AuthenticationAPIView.as_view(),
        {"action": "verify-email"},
        name="auth-verify-email-alias",
    ),
    path(
        "resend-otp/",
        AuthenticationAPIView.as_view(),
        {"action": "resend-otp"},
        name="auth-resend-otp",
    ),
    path(
        "refresh-token/",
        AuthenticationAPIView.as_view(),
        {"action": "refresh-token"},
        name="auth-refresh-token",
    ),
    path("logout/", LogoutView.as_view(), name="auth-logout"),
    path(
        "reset-password/",
        AuthenticationAPIView.as_view(),
        {"action": "reset_password"},
        name="auth-reset-password",
    ),
    path(
        "reset-password/confirm/",
        AuthenticationAPIView.as_view(),
        {"action": "reset_password_confirm"},
        name="auth-reset-password-confirm",
    ),
    path(
        "reset_password/",
        AuthenticationAPIView.as_view(),
        {"action": "reset_password"},
        name="auth-reset-password-legacy",
    ),
    path(
        "reset_password/confirm/",
        AuthenticationAPIView.as_view(),
        {"action": "reset_password_confirm"},
        name="auth-reset-password-confirm-legacy",
    ),
    path(
        "change-password/",
        AuthenticationAPIView.as_view(),
        {"action": "change_password"},
        name="auth-change-password",
    ),
    path(
        "change_password/",
        AuthenticationAPIView.as_view(),
        {"action": "change_password"},
        name="auth-change-password-legacy",
    ),
    path(
        "delete-account/",
        AuthenticationAPIView.as_view(),
        {"action": "delete"},
        name="auth-delete-account",
    ),
    path(
        "delete/",
        AuthenticationAPIView.as_view(),
        {"action": "delete"},
        name="auth-delete",
    ),
]
