from rest_framework import status, viewsets, permissions
from rest_framework.decorators import action
from .permissions import IsPremiumUser
from .serializers import (
    PasswordResetSerializer,
    PasswordResetConfirmSerializer,
    ChangePasswordSerializer,
    AccountDeleteSerializer,
)
import random
import string
from django.core.cache import cache
from django.conf import settings
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework.pagination import PageNumberPagination
from django.contrib.auth.models import User
from django.db.models import Q
from django.utils import timezone
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter
import logging

from .models import (
    UserProfile,
    Favorite,
    Message,
    Like,
    Match,
    UserPreferences,
    Notification,
)

from .serializers import (
    UserRegistrationSerializer,
    EmailVerificationSerializer,
    LoginSerializer,
    UserProfileSerializer,
    UserProfileUpdateSerializer,
    BasicUserSerializer,
    MessageSerializer,
    SendMessageSerializer,
    MatchSerializer,
    FavoriteSerializer,
    FavoriteCreateSerializer,
    PremiumSubscriptionSerializer,
    SubscriptionCreateSerializer,
    PremiumTierSerializer,
    ProfileBoostSerializer,
    UserPreferencesSerializer,
    DiscoverySerializer,
    NotificationSerializer,
)
from .services import (
    EmailService,
    MatchingService,
    PaymentService,
    NotificationService,
    ProfileService,
    SwipeService,
)

from payment.models import PremiumTier


logger = logging.getLogger(__name__)


class StandardResultsSetPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


class SmallResultsSetPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 50


# Authentication Views


class AuthenticationAPIView(APIView):
    """Handle all authentication operations"""

    permission_classes = [permissions.AllowAny]

    def post(self, request, action):
        """Route authentication actions"""
        if action == "register":
            return self.register(request)
        elif action == "login":
            return self.login(request)
        elif action == "reset_password":
            return self.reset_password(request)
        elif action == "change_password":
            return self.change_password(request)
        elif action == "delete":
            return self.delete_account(request)
        elif action == "verify-email":
            return self.verify_email(request)
        elif action == "resend-otp":
            return self.resend_otp(request)
        elif action == "refresh-token":
            return self.refresh_token(request)
        else:
            return Response(
                {"error": "Invalid action"}, status=status.HTTP_400_BAD_REQUEST
            )

    def register(self, request):
        """Register new user"""
        serializer = UserRegistrationSerializer(data=request.data)
        if serializer.is_valid():
            try:
                user = serializer.save()
                return Response(
                    {
                        "success": True,
                        "message": "Registration successful! Please check your email for verification code.",
                        "user_id": user.id,
                    },
                    status=status.HTTP_201_CREATED,
                )
            except Exception as e:
                logger.error(f"Registration failed: {e}")
                return Response(
                    {"error": "Registration failed. Please try again."},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def login(self, request):
        """User login"""
        serializer = LoginSerializer(data=request.data)
        if serializer.is_valid():
            user = serializer.validated_data["user"]

            # Update last active timestamp
            user.profile.last_active = timezone.now()
            user.profile.save()

            # Generate JWT tokens
            refresh = RefreshToken.for_user(user)

            return Response(
                {
                    "success": True,
                    "message": "Login successful",
                    "tokens": {
                        "access": str(refresh.access_token),
                        "refresh": str(refresh),
                    },
                    "user": UserProfileSerializer(
                        user.profile, context={"request": request}
                    ).data,
                },
                status=status.HTTP_200_OK,
            )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def verify_email(self, request):
        """Verify user email with OTP"""
        serializer = EmailVerificationSerializer(data=request.data)
        if serializer.is_valid():
            try:
                user = serializer.verify_email()

                # Generate tokens for newly verified user
                refresh = RefreshToken.for_user(user)

                return Response(
                    {
                        "success": True,
                        "message": "Email verified successfully! Welcome to Flirts!",
                        "tokens": {
                            "access": str(refresh.access_token),
                            "refresh": str(refresh),
                        },
                        "user": UserProfileSerializer(
                            user.profile, context={"request": request}
                        ).data,
                    },
                    status=status.HTTP_200_OK,
                )

            except Exception as e:
                logger.error(f"Email verification failed: {e}")
                return Response(
                    {"error": "Verification failed. Please try again."},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def resend_otp(self, request):
        """Resend OTP to user email"""
        email = request.data.get("email")
        if not email:
            return Response(
                {"error": "Email is required"}, status=status.HTTP_400_BAD_REQUEST
            )

        try:
            user = User.objects.get(email=email, is_active=False)
            if EmailService.send_verification_email(user):
                return Response(
                    {
                        "success": True,
                        "message": "New verification code sent to your email",
                    }
                )
            else:
                return Response(
                    {"error": "Failed to send email. Please try again."},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )
        except User.DoesNotExist:
            return Response(
                {"error": "User not found or already verified"},
                status=status.HTTP_404_NOT_FOUND,
            )

    def refresh_token(self, request):
        """Refresh access token using refresh token"""
        refresh_token = request.data.get("refresh_token")
        if not refresh_token:
            return Response(
                {"error": "Refresh token is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            refresh = RefreshToken(refresh_token)
            user = refresh.user

            return Response(
                {
                    "success": True,
                    "tokens": {
                        "access": str(refresh.access_token),
                        "refresh": str(refresh),
                    },
                    "user": UserProfileSerializer(
                        user.profile, context={"request": request}
                    ).data,
                }
            )

        except Exception as e:
            logger.error(f"Token refresh failed: {e}")
            return Response(
                {"error": "Invalid refresh token"}, status=status.HTTP_401_UNAUTHORIZED
            )

    def reset_password(self, request):
        """Initialize password reset process"""
        serializer = PasswordResetSerializer(data=request.data)
        if serializer.is_valid():
            try:
                email = serializer.validated_data["email"]
                user = User.objects.get(email=email, is_active=True)

                # Generate reset token
                token = "".join(
                    random.choices(string.ascii_letters + string.digits, k=32)
                )

                # Store token in cache with expiry
                cache_key = f"pwd_reset_{token}"
                cache.set(cache_key, user.id, timeout=3600)  # 1 hour expiry

                # Send reset email
                reset_url = f"{settings.FRONTEND_URL}/reset-password?token={token}&email={email}"
                EmailService.send_password_reset_email(user, reset_url)

                return Response(
                    {
                        "success": True,
                        "message": "Password reset instructions sent to your email",
                    }
                )
            except User.DoesNotExist:
                # Return success even if email not found for security
                return Response(
                    {
                        "success": True,
                        "message": "If an account exists with this email, reset instructions have been sent",
                    }
                )
            except Exception as e:
                logger.error(f"Password reset failed: {e}")
                return Response(
                    {"error": "Failed to process password reset"},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def change_password(self, request):
        """Change user password"""
        if not request.user.is_authenticated:
            return Response(
                {"error": "Authentication required"},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        serializer = ChangePasswordSerializer(
            data=request.data, context={"request": request}
        )
        if serializer.is_valid():
            try:
                # Change password
                user = request.user
                user.set_password(serializer.validated_data["new_password"])
                user.save()

                # Invalidate all existing tokens
                RefreshToken.for_user(user)

                return Response(
                    {
                        "success": True,
                        "message": "Password changed successfully. Please login with your new password.",
                    }
                )
            except Exception as e:
                logger.error(f"Password change failed: {e}")
                return Response(
                    {"error": "Failed to change password"},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete_account(self, request):
        """Delete user account"""
        if not request.user.is_authenticated:
            return Response(
                {"error": "Authentication required"},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        serializer = AccountDeleteSerializer(
            data=request.data, context={"request": request}
        )
        if serializer.is_valid():
            try:
                user = request.user

                # Store deletion reason if provided
                delete_reason = serializer.validated_data.get("delete_reason")
                if delete_reason:
                    logger.info(
                        f"Account deletion reason for user {user.id}: {delete_reason}"
                    )

                # Perform cleanup
                # Cancel premium subscription if exists
                if hasattr(user, "premium_subscription"):
                    PaymentService.cancel_subscription(user)

                # Delete user and related data
                user.is_active = False
                # Preserve email history
                user.email = f"deleted_{user.id}_{user.email}"
                # Preserve username history
                user.username = f"deleted_{user.id}_{user.username}"
                user.save()

                return Response(
                    {"success": True, "message": "Account deleted successfully"}
                )
            except Exception as e:
                logger.error(f"Account deletion failed: {e}")
                return Response(
                    {"error": "Failed to delete account"},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class LogoutView(APIView):
    """Handle user logout"""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        try:
            # Blacklist the token
            refresh_token = request.data.get("refresh_token")
            token = RefreshToken(refresh_token)
            token.blacklist()

            return Response({"success": True, "message": "Successfully logged out"})
        except Exception as e:
            return Response(
                {"error": "Invalid token"}, status=status.HTTP_400_BAD_REQUEST
            )


# Profile Management Views
class UserProfileViewSet(viewsets.ModelViewSet):
    """Complete user profile management"""

    serializer_class = UserProfileSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    search_fields = ["user__username", "about_section", "passions"]
    ordering_fields = ["age", "last_active"]
    filterset_fields = ["university", "gender", "age"]

    def get_queryset(self):
        """Get profiles excluding current user"""
        return (
            UserProfile.objects.select_related("user")
            .exclude(user=self.request.user)
            .filter(user__is_active=True)
        )

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["request"] = self.request
        return context

    @action(detail=False, methods=["get", "patch"])
    def me(self, request):
        """Get or update current user's profile"""
        profile = request.user.profile

        if request.method == "GET":
            serializer = UserProfileSerializer(profile, context={"request": request})
            return Response(serializer.data)

        elif request.method == "PATCH":
            serializer = UserProfileUpdateSerializer(
                profile, data=request.data, partial=True, context={"request": request}
            )
            if serializer.is_valid():
                serializer.save()
                # Return updated profile
                updated_profile = UserProfileSerializer(
                    profile, context={"request": request}
                )
                return Response(
                    {
                        "success": True,
                        "message": "Profile updated successfully",
                        "profile": updated_profile.data,
                    }
                )
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["get"])
    def discover(self, request):
        """Get potential matches for discovery/swiping"""
        try:
            # Check if user can swipe
            can_swipe, message = SwipeService.can_user_swipe(request.user)
            if not can_swipe:
                return Response(
                    {"error": message, "upgrade_required": True},
                    status=status.HTTP_429_TOO_MANY_REQUESTS,
                )

            # Get potential matches
            potential_matches = MatchingService.get_potential_matches(
                request.user, limit=10
            )

            if not potential_matches:
                return Response(
                    {"message": "No more potential matches available", "matches": []}
                )

            serializer = DiscoverySerializer(
                [user.profile for user in potential_matches],
                many=True,
                context={"request": request},
            )

            return Response(
                {
                    "success": True,
                    "matches": serializer.data,
                    "swipe_info": {"can_swipe": can_swipe, "message": message},
                }
            )

        except Exception as e:
            logger.error(f"Discovery error: {e}")
            return Response(
                {"error": "Failed to load matches"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=True, methods=["post"])
    def view(self, request, user_id=None):
        """Record profile view and return profile data"""
        try:
            viewed_user = get_object_or_404(User, pk=user_id)

            # Don't record self-views
            if viewed_user != request.user:
                from .models import UserProfileViewers

                UserProfileViewers.objects.get_or_create(
                    viewer=request.user,
                    viewed_user=viewed_user,
                    defaults={"is_incognito": request.user.profile.incognito_mode},
                )

            profile_data = UserProfileSerializer(
                viewed_user.profile, context={"request": request}
            ).data

            return Response({"success": True, "profile": profile_data})

        except Exception as e:
            logger.error(f"Profile view error: {e}")
            return Response(
                {"error": "Failed to load profile"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=False, methods=["get"])
    def viewers(self, request):
        """Get users who viewed current user's profile"""
        viewers = request.user.viewed_by.select_related("viewer__profile").order_by(
            "-timestamp"
        )

        # Paginate results
        page = self.paginate_queryset([view.viewer.profile for view in viewers])
        if page is not None:
            serializer = BasicUserSerializer(
                page, many=True, context={"request": request}
            )
            return self.get_paginated_response(serializer.data)

        serializer = BasicUserSerializer(
            [view.viewer.profile for view in viewers],
            many=True,
            context={"request": request},
        )
        return Response(serializer.data)

    @action(detail=False, methods=["get"])
    def stats(self, request):
        """Get user profile statistics"""
        profile = request.user.profile

        stats = {
            "profile_views": request.user.viewed_by.count(),
            "likes_received": request.user.received_likes.count(),
            "likes_given": request.user.given_likes.count(),
            "matches": Match.objects.filter(
                Q(user1=request.user) | Q(user2=request.user), is_active=True
            ).count(),
            "messages_sent": request.user.sent_messages.count(),
            "messages_received": request.user.received_messages.count(),
            "is_premium": profile.is_premium,
            "swipes_remaining": (
                50 - profile.daily_swipes_count
                if not profile.is_premium
                else "unlimited"
            ),
            "super_likes_remaining": profile.super_likes_remaining,
            "boosts_remaining": profile.boosts_remaining,
        }

        return Response(stats)


# Matching and Swiping Views
class SwipeAPIView(APIView):
    """Handle swiping actions (like/pass/super like)"""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, action):
        """Handle swipe actions"""
        user_id = request.data.get("user_id")
        if not user_id:
            return Response(
                {"error": "user_id is required"}, status=status.HTTP_400_BAD_REQUEST
            )

        try:
            target_user = get_object_or_404(User, pk=user_id)

            if target_user == request.user:
                return Response(
                    {"error": "Cannot swipe on yourself"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            # Check swipe limits
            can_swipe, message = SwipeService.can_user_swipe(request.user)
            if not can_swipe:
                return Response(
                    {"error": message, "upgrade_required": True},
                    status=status.HTTP_429_TOO_MANY_REQUESTS,
                )

            if action == "like":
                return self.like_user(request.user, target_user, "regular")
            elif action == "super-like":
                return self.like_user(request.user, target_user, "super")
            elif action == "pass":
                return self.pass_user(request.user, target_user)
            else:
                return Response(
                    {"error": "Invalid action"}, status=status.HTTP_400_BAD_REQUEST
                )

        except Exception as e:
            logger.error(f"Swipe error: {e}")
            return Response(
                {"error": "Swipe action failed"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def like_user(self, user, target_user, like_type):
        """Handle like/super like"""
        # Check super like availability
        if like_type == "super":
            if user.profile.super_likes_remaining <= 0 and not user.profile.is_premium:
                return Response(
                    {"error": "No super likes remaining", "upgrade_required": True},
                    status=status.HTTP_403_FORBIDDEN,
                )

            # Decrement super likes for non-premium users
            if not user.profile.is_premium:
                user.profile.super_likes_remaining = max(
                    0, user.profile.super_likes_remaining - 1
                )
                user.profile.save()

        # Create like and check for match
        like, is_match = MatchingService.create_like(user, target_user, like_type)

        if not like:
            return Response(
                {"error": "Already liked this user"}, status=status.HTTP_400_BAD_REQUEST
            )

        # Record swipe history
        SwipeService.record_swipe(
            user, target_user, "super_like" if like_type == "super" else "like"
        )

        # Increment swipe count
        SwipeService.increment_swipe_count(user)

        # Send notification to liked user
        NotificationService.create_like_notification(user, target_user, like_type)

        response_data = {
            "success": True,
            "is_match": is_match,
            "message": (
                "It's a match! 💕"
                if is_match
                else f"{'Super l' if like_type == 'super' else 'L'}ike sent!"
            ),
        }

        if is_match:
            # Include match data
            match = Match.objects.filter(
                Q(user1=user, user2=target_user) | Q(user1=target_user, user2=user),
                is_active=True,
            ).first()
            if match:
                response_data["match"] = MatchSerializer(
                    match, context={"request": self.request}
                ).data

        return Response(response_data)

    def pass_user(self, user, target_user):
        """Handle pass action"""
        # Record swipe history
        SwipeService.record_swipe(user, target_user, "pass")

        # Increment swipe count
        SwipeService.increment_swipe_count(user)

        return Response({"success": True, "message": "Passed"})


# Matching Views


class MatchViewSet(viewsets.ReadOnlyModelViewSet):
    """Handle matches and conversations"""

    serializer_class = MatchSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        """Get user's matches"""
        return (
            Match.objects.filter(
                Q(user1=self.request.user) | Q(user2=self.request.user), is_active=True
            )
            .select_related("user1__profile", "user2__profile")
            .order_by("-created_at")
        )

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["request"] = self.request
        return context

    @action(detail=True, methods=["delete"])
    def unmatch(self, request, pk=None):
        """Unmatch with a user"""
        try:
            match = self.get_object()
            match.is_active = False
            match.save()

            # Update likes to reflect unmatch
            other_user = match.user2 if match.user1 == request.user else match.user1
            Like.objects.filter(
                Q(liker=request.user, liked_user=other_user)
                | Q(liker=other_user, liked_user=request.user),
                is_match=True,
            ).update(is_match=False)

            return Response({"success": True, "message": "Successfully unmatched"})

        except Exception as e:
            logger.error(f"Unmatch error: {e}")
            return Response(
                {"error": "Failed to unmatch"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=False, methods=["get"])
    def conversations(self, request):
        """Get conversation list with preview"""
        try:
            conversations = MatchingService.get_user_conversations(request.user)
            return Response({"success": True, "conversations": conversations})
        except Exception as e:
            logger.error(f"Conversations error: {e}")
            return Response(
                {"error": "Failed to load conversations"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


# Messaging Views
class MessageViewSet(viewsets.ModelViewSet):
    """Handle messaging between matched users"""

    serializer_class = MessageSerializer
    permission_classes = [permissions.IsAuthenticated, IsPremiumUser]
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        """Get messages for current user"""
        return (
            Message.objects.filter(
                Q(sender=self.request.user) | Q(recipient=self.request.user)
            )
            .select_related("sender__profile", "recipient__profile")
            .order_by("-timestamp")
        )

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["request"] = self.request
        return context

    def create(self, request):
        """Send a new message"""
        serializer = SendMessageSerializer(
            data=request.data, context={"request": request}
        )
        if serializer.is_valid():
            try:
                recipient = User.objects.get(
                    id=serializer.validated_data["recipient_id"]
                )
                content = serializer.validated_data["content"]

                # Create message
                message = Message.objects.create(
                    sender=request.user, recipient=recipient, content=content
                )

                # Send notification
                NotificationService.create_message_notification(
                    request.user, recipient, content
                )

                # Return message data
                response_serializer = MessageSerializer(
                    message, context={"request": request}
                )
                return Response(
                    {
                        "success": True,
                        "message": "Message sent",
                        "data": response_serializer.data,
                    },
                    status=status.HTTP_201_CREATED,
                )

            except Exception as e:
                logger.error(f"Message send error: {e}")
                return Response(
                    {"error": "Failed to send message"},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["get"])
    def conversation(self, request):
        """Get conversation with specific user"""
        other_user_id = request.query_params.get("user_id")
        if not other_user_id:
            return Response(
                {"error": "user_id parameter is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            other_user = get_object_or_404(User, pk=other_user_id)

            # Check if users are matched
            if not MatchingService.are_matched(request.user, other_user):
                return Response(
                    {"error": "Can only view conversations with matched users"},
                    status=status.HTTP_403_FORBIDDEN,
                )

            # Get conversation messages
            messages = (
                Message.objects.filter(
                    Q(sender=request.user, recipient=other_user)
                    | Q(sender=other_user, recipient=request.user)
                )
                .select_related("sender__profile", "recipient__profile")
                .order_by("timestamp")
            )

            # Mark messages as read
            Message.objects.filter(
                sender=other_user, recipient=request.user, is_read=False
            ).update(is_read=True, read_at=timezone.now())

            # Paginate messages
            page = self.paginate_queryset(messages)
            if page is not None:
                serializer = MessageSerializer(
                    page, many=True, context={"request": request}
                )
                return self.get_paginated_response(serializer.data)

            serializer = MessageSerializer(
                messages, many=True, context={"request": request}
            )
            return Response(
                {
                    "success": True,
                    "messages": serializer.data,
                    "other_user": BasicUserSerializer(
                        other_user, context={"request": request}
                    ).data,
                }
            )

        except Exception as e:
            logger.error(f"Conversation error: {e}")
            return Response(
                {"error": "Failed to load conversation"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


# Premium Features Views


class PremiumAPIView(APIView):
    """Handle premium subscription and features"""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        """Get premium tiers and user's current subscription"""
        try:
            # Get available tiers
            tiers = PremiumTier.objects.filter(is_active=True)
            tier_serializer = PremiumTierSerializer(tiers, many=True)

            # Get user's current subscription
            subscription = None
            subscription_data = None
            try:
                subscription = request.user.premium_subscription
                subscription_data = PremiumSubscriptionSerializer(subscription).data
            except:
                pass

            return Response(
                {
                    "tiers": tier_serializer.data,
                    "current_subscription": subscription_data,
                    "is_premium": subscription.is_active() if subscription else False,
                }
            )

        except Exception as e:
            logger.error(f"Premium get error: {e}")
            return Response(
                {"error": "Failed to load premium data"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def post(self, request, action):
        """Handle premium actions"""
        if action == "subscribe":
            return self.create_subscription(request)
        elif action == "cancel":
            return self.cancel_subscription(request)
        elif action == "boost":
            return self.boost_profile(request)
        else:
            return Response(
                {"error": "Invalid action"}, status=status.HTTP_400_BAD_REQUEST
            )

    def create_subscription(self, request):
        """Create premium subscription"""
        serializer = SubscriptionCreateSerializer(data=request.data)
        if serializer.is_valid():
            try:
                subscription = PaymentService.create_subscription(
                    user=request.user,
                    tier_id=serializer.validated_data["tier_id"],
                    payment_method_id=serializer.validated_data["payment_method_id"],
                    billing_cycle=serializer.validated_data["billing_cycle"],
                )

                response_serializer = PremiumSubscriptionSerializer(subscription)
                return Response(
                    {
                        "success": True,
                        "message": "Subscription created successfully!",
                        "subscription": response_serializer.data,
                    },
                    status=status.HTTP_201_CREATED,
                )

            except Exception as e:
                logger.error(f"Subscription creation error: {e}")
                return Response(
                    {"error": "Failed to create subscription. Please try again."},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def cancel_subscription(self, request):
        """Cancel premium subscription"""
        try:
            if not hasattr(request.user, "premium_subscription"):
                return Response(
                    {"error": "No active subscription found"},
                    status=status.HTTP_404_NOT_FOUND,
                )

            success = PaymentService.cancel_subscription(request.user)
            if success:
                return Response(
                    {
                        "success": True,
                        "message": "Subscription will end at the current period",
                    }
                )
            else:
                return Response(
                    {"error": "Failed to cancel subscription"},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

        except Exception as e:
            logger.error(f"Subscription cancellation error: {e}")
            return Response(
                {"error": "Failed to cancel subscription"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def boost_profile(self, request):
        """Boost user's profile"""
        try:
            boost = ProfileService.boost_profile(request.user)
            serializer = ProfileBoostSerializer(boost)

            return Response(
                {
                    "success": True,
                    "message": "Profile boosted for 30 minutes!",
                    "boost": serializer.data,
                }
            )

        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)


# Favorites Views


class FavoriteViewSet(viewsets.ModelViewSet):
    """Handle user favorites"""

    serializer_class = FavoriteSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        return (
            Favorite.objects.filter(user=self.request.user)
            .select_related("favorite_user__profile")
            .order_by("-timestamp")
        )

    def create(self, request):
        """Add user to favorites"""
        serializer = FavoriteCreateSerializer(
            data=request.data, context={"request": request}
        )
        if serializer.is_valid():
            try:
                favorite_user = User.objects.get(
                    id=serializer.validated_data["user_id"]
                )

                favorite = Favorite.objects.create(
                    user=request.user, favorite_user=favorite_user
                )

                response_serializer = FavoriteSerializer(favorite)
                return Response(
                    {
                        "success": True,
                        "message": "Added to favorites",
                        "favorite": response_serializer.data,
                    },
                    status=status.HTTP_201_CREATED,
                )

            except Exception as e:
                logger.error(f"Add favorite error: {e}")
                return Response(
                    {"error": "Failed to add to favorites"},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def destroy(self, request, pk=None):
        """Remove from favorites"""
        try:
            favorite = get_object_or_404(Favorite, pk=pk, user=request.user)
            favorite.delete()

            return Response({"success": True, "message": "Removed from favorites"})

        except Exception as e:
            logger.error(f"Remove favorite error: {e}")
            return Response(
                {"error": "Failed to remove from favorites"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


# User Preferences Views


class UserPreferencesAPIView(APIView):
    """Handle user preferences and settings"""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        """Get user preferences"""
        try:
            preferences, created = UserPreferences.objects.get_or_create(
                user=request.user
            )
            serializer = UserPreferencesSerializer(preferences)
            return Response(serializer.data)

        except Exception as e:
            logger.error(f"Get preferences error: {e}")
            return Response(
                {"error": "Failed to load preferences"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def patch(self, request):
        """Update user preferences"""
        try:
            preferences, created = UserPreferences.objects.get_or_create(
                user=request.user
            )

            serializer = UserPreferencesSerializer(
                preferences, data=request.data, partial=True
            )

            if serializer.is_valid():
                serializer.save()
                return Response(
                    {
                        "success": True,
                        "message": "Preferences updated",
                        "preferences": serializer.data,
                    }
                )

            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        except Exception as e:
            logger.error(f"Update preferences error: {e}")
            return Response(
                {"error": "Failed to update preferences"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


# Notification Views
class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    """Handle user notifications"""

    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user).order_by(
            "-created_at"
        )

    @action(detail=True, methods=["patch"])
    def mark_read(self, request, pk=None):
        """Mark notification as read"""
        try:
            notification = get_object_or_404(Notification, pk=pk, user=request.user)
            notification.is_read = True
            notification.save()

            return Response({"success": True, "message": "Notification marked as read"})

        except Exception as e:
            logger.error(f"Mark notification read error: {e}")
            return Response(
                {"error": "Failed to mark notification as read"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=False, methods=["patch"])
    def mark_all_read(self, request):
        """Mark all notifications as read"""
        try:
            Notification.objects.filter(user=request.user, is_read=False).update(
                is_read=True
            )

            return Response(
                {"success": True, "message": "All notifications marked as read"}
            )

        except Exception as e:
            logger.error(f"Mark all notifications read error: {e}")
            return Response(
                {"error": "Failed to mark notifications as read"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=False, methods=["delete"])
    def clear_all(self, request):
        """Clear all notifications"""
        try:
            Notification.objects.filter(user=request.user).delete()

            return Response({"success": True, "message": "All notifications cleared"})

        except Exception as e:
            logger.error(f"Clear notifications error: {e}")
            return Response(
                {"error": "Failed to clear notifications"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
