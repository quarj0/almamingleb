import logging
import random
import string

from django.conf import settings
from django.contrib.auth.models import User
from django.core.cache import cache
from django.utils import timezone
from rest_framework import permissions, status, serializers
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from profiles.serializers import BasicUserSerializer
from authentication.serializers import (
    AccountDeleteSerializer,
    ChangePasswordSerializer,
    EmailVerificationSerializer,
    LoginSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetSerializer,
    UserRegistrationSerializer,
)
from common.services import EmailService

logger = logging.getLogger(__name__)


class AuthenticationAPIView(APIView):
    """Handle all authentication operations"""

    permission_classes = [permissions.AllowAny]

    def post(self, request, action):
        """Route authentication actions"""
        if action == "register":
            return self.register(request)
        if action == "login":
            return self.login(request)
        if action == "reset_password":
            return self.reset_password(request)
        if action == "reset_password_confirm":
            return self.reset_password_confirm(request)
        if action == "change_password":
            return self.change_password(request)
        if action == "delete":
            return self.delete_account(request)
        if action == "verify-email":
            return self.verify_email(request)
        if action == "resend-otp":
            return self.resend_otp(request)
        if action == "refresh-token":
            return self.refresh_token(request)

        return Response({"error": "Invalid action"}, status=status.HTTP_400_BAD_REQUEST)

    def register(self, request):
        serializer = UserRegistrationSerializer(data=request.data)
        if serializer.is_valid():
            try:
                # Create user but don't save yet
                user = serializer.create(serializer.validated_data)

                # Try to send verification email first
                try:
                    EmailService.send_verification_email(user)
                except Exception as email_exc:
                    # Log the specific email error
                    logger.error(
                        "Failed to send verification email: %s",
                        str(email_exc),
                        exc_info=True,
                    )
                    return Response(
                        {
                            "error": "We couldn't send the verification email. Please try again later."
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                # If email sent successfully, save the user
                user.save()

                return Response(
                    {
                        "success": True,
                        "message": "Registration successful! Please check your email for verification code.",
                        "user_id": user.id,
                    },
                    status=status.HTTP_201_CREATED,
                )
            except serializers.ValidationError as exc:
                logger.warning("Registration blocked: %s", exc)
                return Response(exc.detail, status=status.HTTP_400_BAD_REQUEST)
            except Exception as exc:
                logger.error("Registration failed: %s", exc, exc_info=True)
                return Response(
                    {"error": "Registration failed. Please try again."},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def login(self, request):
        serializer = LoginSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.validated_data["user"]

            user.profile.last_active = timezone.now()
            user.profile.save()

            refresh = RefreshToken.for_user(user)

            return Response(
                {
                    "success": True,
                    "message": "Login successful",
                    "tokens": {
                        "access": str(refresh.access_token),
                        "refresh": str(refresh),
                    },
                    "user": BasicUserSerializer(
                        user, context={"request": request}
                    ).data,
                },
                status=status.HTTP_200_OK,
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def verify_email(self, request):
        serializer = EmailVerificationSerializer(data=request.data)
        if serializer.is_valid():
            try:
                user = serializer.verify_email()
                refresh = RefreshToken.for_user(user)

                return Response(
                    {
                        "success": True,
                        "message": "Email verified successfully! Welcome to Flirts!",
                        "tokens": {
                            "access": str(refresh.access_token),
                            "refresh": str(refresh),
                        },
                        "user": BasicUserSerializer(
                            user, context={"request": request}
                        ).data,
                    },
                    status=status.HTTP_200_OK,
                )
            except Exception as exc:
                logger.error("Email verification failed: %s", exc)
                return Response(
                    {"error": "Verification failed. Please try again."},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def resend_otp(self, request):
        email = request.data.get("email")
        if not email:
            return Response(
                {"error": "Email is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user = User.objects.get(email=email)
            if not EmailService.send_verification_email(user):
                return Response(
                    {"error": "Failed to resend OTP. Please try again later."},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

            return Response(
                {"success": True, "message": "Verification code sent successfully."},
                status=status.HTTP_200_OK,
            )

        except User.DoesNotExist:
            return Response(
                {"error": "User with this email does not exist."},
                status=status.HTTP_404_NOT_FOUND,
            )
        except Exception as exc:
            logger.error("Failed to resend OTP: %s", exc)
            return Response(
                {"error": "Failed to resend OTP. Please try again later."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def reset_password(self, request):
        serializer = PasswordResetSerializer(data=request.data)
        if serializer.is_valid():
            email = serializer.validated_data["email"]
            try:
                user = User.objects.get(email=email)
                token = "".join(
                    random.choices(string.ascii_letters + string.digits, k=32)
                )

                cache.set(
                    f"password_reset_{token}",
                    user.id,
                    timeout=getattr(settings, "PASSWORD_RESET_TIMEOUT", 3600),
                )

                reset_url = f"{settings.FRONTEND_URL}/reset-password?token={token}&email={email}"
                if EmailService.send_password_reset_email(user, reset_url):
                    return Response(
                        {
                            "success": True,
                            "message": "Password reset instructions have been sent to your email.",
                        }
                    )

                return Response(
                    {"error": "Failed to send reset email. Please try again later."},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

            except User.DoesNotExist:
                return Response(
                    {"error": "User with this email does not exist."},
                    status=status.HTTP_404_NOT_FOUND,
                )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def reset_password_confirm(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        if serializer.is_valid():
            token = serializer.validated_data["token"]
            email = serializer.validated_data["email"]
            cache_key = f"password_reset_{token}"
            user_id = cache.get(cache_key)

            if not user_id:
                return Response(
                    {"error": "Invalid or expired reset token."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            try:
                user = User.objects.get(id=user_id, email=email)
            except User.DoesNotExist:
                return Response(
                    {"error": "Invalid reset token or email."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            user.set_password(serializer.validated_data["new_password"])
            user.save()
            cache.delete(cache_key)

            return Response(
                {
                    "success": True,
                    "message": "Password has been reset successfully.",
                },
                status=status.HTTP_200_OK,
            )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def change_password(self, request):
        data = request.data.copy()
        if "current_password" in data and "old_password" not in data:
            data["old_password"] = data.get("current_password")
        if "confirm_new_password" in data and "confirm_password" not in data:
            data["confirm_password"] = data.get("confirm_new_password")
        serializer = ChangePasswordSerializer(data=data, context={"request": request})
        if serializer.is_valid():
            user = request.user
            user.set_password(serializer.validated_data["new_password"])
            user.save()
            return Response(
                {"success": True, "message": "Password updated successfully."},
                status=status.HTTP_200_OK,
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete_account(self, request):
        serializer = AccountDeleteSerializer(
            data=request.data, context={"request": request}
        )
        if serializer.is_valid():
            user = request.user
            user.delete()
            return Response(
                {"success": True, "message": "Account deleted successfully."},
                status=status.HTTP_200_OK,
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def refresh_token(self, request):
        refresh_token = request.data.get("refresh_token")
        if not refresh_token:
            return Response(
                {"error": "Refresh token is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            refresh = RefreshToken(refresh_token)
            data = {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
            }
            return Response(
                {"success": True, "tokens": data}, status=status.HTTP_200_OK
            )
        except Exception as exc:
            logger.error("Token refresh failed: %s", exc)
            return Response(
                {"error": "Invalid or expired refresh token."},
                status=status.HTTP_400_BAD_REQUEST,
            )


class LogoutView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        try:
            refresh_token = request.data.get("refresh_token")
            if refresh_token:
                token = RefreshToken(refresh_token)
                if hasattr(token, "blacklist"):
                    try:
                        token.blacklist()
                    except Exception as blacklist_exc:
                        # Avoid failing logout if DB migrations are pending or table missing
                        logger.warning(
                            "Refresh token blacklist skipped: %s", blacklist_exc
                        )
            return Response({"success": True, "message": "Logged out successfully."})
        except Exception as exc:
            logger.error("Logout failed: %s", exc)
            return Response(
                {"error": "Logout failed. Please try again."},
                status=status.HTTP_400_BAD_REQUEST,
            )
