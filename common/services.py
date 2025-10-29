from matchmaking.models import Like, Match, SwipeHistory, UserPreferences
from messaging.models import Message
from notifications.models import Notification
from profiles.models import (
    Interest,
    Photo,
    ProfileBoost,
    UserInterest,
    UserLocation,
    UserProfile,
)
from typing import List, Optional, Dict, Any
import math
import random
import string
from datetime import timedelta, date
from django.utils import timezone
from django.db.models import Q, Exists, OuterRef
import requests
import json
from decimal import Decimal
from django.conf import settings
from django.contrib.auth.models import User
from django.core.mail import send_mail

from django.core.mail import EmailMultiAlternatives

import random, string, smtplib, logging

from payment.models import PremiumSubscription, PremiumTier
from authentication.models import EmailVerification


class EmailService:
    BRAND_COLOR = "#ec4899"  # Flirts pink

    @staticmethod
    def _get_from_email() -> str:
        """Resolve the from email setting with a sensible fallback."""
        from_email = getattr(settings, "DEFAULT_FROM_EMAIL", "") or getattr(
            settings, "EMAIL_HOST_USER", ""
        )
        if not from_email:
            raise ValueError(
                "No sender email configured. Check EMAIL_HOST_USER or DEFAULT_FROM_EMAIL settings."
            )
        return from_email

    @staticmethod
    def _test_smtp_connection() -> None:
        """Test SMTP connection before sending."""
        logger = logging.getLogger("django.mail")

        try:
            logger.debug("Testing SMTP connection...")
            with smtplib.SMTP(
                settings.EMAIL_HOST, settings.EMAIL_PORT, timeout=20
            ) as server:
                if getattr(settings, "EMAIL_USE_TLS", False):
                    server.starttls()
                if settings.EMAIL_HOST_USER and settings.EMAIL_HOST_PASSWORD:
                    server.login(settings.EMAIL_HOST_USER, settings.EMAIL_HOST_PASSWORD)
            logger.debug("SMTP connection test successful")
        except Exception as e:
            logger.error(f"SMTP connection test failed: {e}", exc_info=True)
            raise

    # ------------------------------------------------------------
    # 🔹 Helper to send professional HTML email
    # ------------------------------------------------------------
    @staticmethod
    def _send_html_email(
        subject: str, to: str, text_message: str, html_body: str
    ) -> None:
        email = EmailMultiAlternatives(
            subject=subject,
            body=text_message,
            from_email=EmailService._get_from_email(),
            to=[to],
        )
        email.attach_alternative(html_body, "text/html")
        email.send(fail_silently=False)

    # ------------------------------------------------------------
    # 🔸 Verification Email
    # ------------------------------------------------------------
    @staticmethod
    def send_verification_email(user: User) -> bool:
        """Send a professional verification email."""
        logger = logging.getLogger("django.mail")

        otp = "".join(random.choices(string.digits, k=6))
        expires_at = timezone.now() + timedelta(minutes=5)

        try:
            EmailService._test_smtp_connection()

            EmailVerification.objects.update_or_create(
                user=user,
                defaults={
                    "otp": otp,
                    "is_verified": False,
                    "created_at": timezone.now(),
                    "expires_at": expires_at,
                },
            )

            subject = "Verify Your Email - Flirts"
            text_message = (
                f"Hi {user.username}, your Flirts verification code is {otp}."
            )

            html_body = f"""
            <html>
            <body style="font-family: Arial, sans-serif; background: #f9fafb; padding: 30px;">
              <div style="max-width: 500px; margin: auto; background: #fff; border-radius: 10px; box-shadow: 0 3px 8px rgba(0,0,0,0.1); overflow: hidden;">
                <div style="background-color: {EmailService.BRAND_COLOR}; color: white; padding: 18px;">
                  <h2 style="margin:0;">Flirts Email Verification</h2>
                </div>
                <div style="padding: 24px; color: #333;">
                  <p>Hi <strong>{user.username}</strong>,</p>
                  <p>Welcome to <b>Flirts</b> 🎉<br>
                  Use the code below to verify your email address:</p>
                  <div style="text-align:center; font-size:30px; color:{EmailService.BRAND_COLOR}; font-weight:bold; letter-spacing:4px;">
                    {otp}
                  </div>
                  <p>This code expires in <strong>5 minutes</strong>.</p>
                  <p style="font-size:13px; color:#888;">If you didn't sign up, you can ignore this email.</p>
                </div>
                <div style="background:#f3f4f6; text-align:center; padding:12px; font-size:12px; color:#777;">
                  © {timezone.now().year} Flirts — All rights reserved.
                </div>
              </div>
            </body>
            </html>
            """

            EmailService._send_html_email(subject, user.email, text_message, html_body)
            logger.info(f"Verification email sent successfully to {user.email}")
            return True

        except Exception as e:
            logger.error(f"Failed to send verification email: {e}", exc_info=True)
            EmailVerification.objects.filter(user=user).delete()
            return False

    # ------------------------------------------------------------
    # 🔸 Password Reset Email
    # ------------------------------------------------------------
    @staticmethod
    def send_password_reset_email(user: User, reset_url: str) -> bool:
        """Send a professional password reset email."""
        try:
            subject = "Reset Your Password - Flirts"
            text_message = f"Reset your Flirts password using this link: {reset_url}"

            html_body = f"""
            <html>
            <body style="font-family: Arial, sans-serif; background: #f9fafb; padding: 30px;">
              <div style="max-width: 500px; margin:auto; background:white; border-radius:10px; box-shadow:0 2px 8px rgba(0,0,0,0.1); overflow:hidden;">
                <div style="background-color:{EmailService.BRAND_COLOR}; color:white; padding:18px;">
                  <h2 style="margin:0;">Password Reset Request</h2>
                </div>
                <div style="padding:24px; color:#333;">
                  <p>Hi <strong>{user.username}</strong>,</p>
                  <p>We received a request to reset your password for your <b>Flirts</b> account.</p>
                  <p style="text-align:center; margin:30px 0;">
                    <a href="{reset_url}" style="background:{EmailService.BRAND_COLOR}; color:white; padding:12px 20px; text-decoration:none; border-radius:6px;">Reset Password</a>
                  </p>
                  <p>If you didn’t request this, you can safely ignore this email.</p>
                </div>
                <div style="background:#f3f4f6; text-align:center; padding:12px; font-size:12px; color:#777;">
                  © {timezone.now().year} Flirts — All rights reserved.
                </div>
              </div>
            </body>
            </html>
            """

            EmailService._send_html_email(subject, user.email, text_message, html_body)
            return True
        except Exception as e:
            logging.error(f"Failed to send password reset email: {e}", exc_info=True)
            return False

    # ------------------------------------------------------------
    # 🔸 Match Notification Email
    # ------------------------------------------------------------
    @staticmethod
    def send_match_notification(user1: User, user2: User) -> bool:
        """Send a professional match notification email to both users."""
        try:
            subject = "It’s a Match! 💕"
            for user, other_user in [(user1, user2), (user2, user1)]:
                text_message = f"Hey {user.username}, you and {other_user.username} just matched on Flirts!"

                html_body = f"""
                <html>
                <body style="font-family: Arial, sans-serif; background: #f9fafb; padding: 30px;">
                  <div style="max-width: 500px; margin:auto; background:white; border-radius:10px; box-shadow:0 2px 8px rgba(0,0,0,0.1); overflow:hidden;">
                    <div style="background-color:{EmailService.BRAND_COLOR}; color:white; padding:18px;">
                      <h2 style="margin:0;">It’s a Match! 💕</h2>
                    </div>
                    <div style="padding:24px; color:#333;">
                      <p>Hey <strong>{user.username}</strong>,</p>
                      <p>You and <strong>{other_user.username}</strong> liked each other on <b>Flirts</b>! 🎉</p>
                      <p style="text-align:center; margin:30px 0;">
                        <a href="https://flirts.app/session" style="background:{EmailService.BRAND_COLOR}; color:white; padding:12px 20px; text-decoration:none; border-radius:6px;">Start Chatting</a>
                      </p>
                      <p style="font-size:13px; color:#888;">Don’t keep them waiting 😉</p>
                    </div>
                    <div style="background:#f3f4f6; text-align:center; padding:12px; font-size:12px; color:#777;">
                      © {timezone.now().year} Flirts — All rights reserved.
                    </div>
                  </div>
                </body>
                </html>
                """
                EmailService._send_html_email(
                    subject, user.email, text_message, html_body
                )
            return True
        except Exception as e:
            logging.error(f"Match notification failed: {e}", exc_info=True)
            return False


class PaymentService:
    # Paystack API base URL
    PAYSTACK_BASE_URL = "https://api.paystack.co"

    @staticmethod
    def get_paystack_headers():
        """Get Paystack API headers"""
        return {
            "Authorization": f"Bearer {settings.PAYSTACK_SECRET_KEY}",
            "Content-Type": "application/json",
        }

    @staticmethod
    def create_paystack_customer(user: User) -> str:
        """Create Paystack customer for user"""
        try:
            url = f"{PaymentService.PAYSTACK_BASE_URL}/customer"

            data = {
                "email": user.email,
                "first_name": user.first_name or user.username,
                "last_name": user.last_name or "",
                "phone": getattr(user.profile, "phone_number", ""),
                "metadata": {"user_id": user.id, "username": user.username},
            }

            response = requests.post(
                url, headers=PaymentService.get_paystack_headers(), json=data
            )

            if response.status_code == 200 or response.status_code == 201:
                result = response.json()
                customer_code = result["data"]["customer_code"]

                # Store customer code in user profile
                user.profile.paystack_customer_code = customer_code
                user.profile.save()

                return customer_code
            else:
                raise Exception(f"Paystack customer creation failed: {response.text}")

        except Exception as e:
            raise Exception(f"Failed to create Paystack customer: {str(e)}")

    @staticmethod
    def initialize_payment(
        user: User, amount: Decimal, tier_name: str, billing_cycle: str
    ) -> dict:
        """Initialize payment with Paystack"""
        try:
            url = f"{PaymentService.PAYSTACK_BASE_URL}/transaction/initialize"

            # Convert amount to kobo (Paystack uses kobo for GHS)
            amount_in_kobo = int(amount * 100)

            # Get or create customer
            if (
                not hasattr(user.profile, "paystack_customer_code")
                or not user.profile.paystack_customer_code
            ):
                customer_code = PaymentService.create_paystack_customer(user)
            else:
                customer_code = user.profile.paystack_customer_code

            data = {
                "email": user.email,
                "amount": amount_in_kobo,
                "currency": "GHS",
                "customer": customer_code,
                "reference": f"flirts_{user.id}_{tier_name}_{billing_cycle}_{timezone.now().timestamp()}",
                "callback_url": f"{settings.FRONTEND_URL}/payment/callback",
                "metadata": {
                    "user_id": user.id,
                    "tier_name": tier_name,
                    "billing_cycle": billing_cycle,
                    "custom_fields": [
                        {
                            "display_name": "Subscription Type",
                            "variable_name": "subscription_type",
                            "value": f"{tier_name} - {billing_cycle.title()}",
                        }
                    ],
                },
                # Support both cards and mobile money for Ghana
                "channels": ["card", "mobile_money"],
            }

            response = requests.post(
                url, headers=PaymentService.get_paystack_headers(), json=data
            )

            if response.status_code == 200:
                result = response.json()
                return {
                    "status": "success",
                    "authorization_url": result["data"]["authorization_url"],
                    "access_code": result["data"]["access_code"],
                    "reference": result["data"]["reference"],
                }
            else:
                raise Exception(f"Payment initialization failed: {response.text}")

        except Exception as e:
            raise Exception(f"Failed to initialize payment: {str(e)}")

    @staticmethod
    def verify_payment(reference: str) -> dict:
        """Verify payment with Paystack"""
        try:
            url = f"{PaymentService.PAYSTACK_BASE_URL}/transaction/verify/{reference}"

            response = requests.get(url, headers=PaymentService.get_paystack_headers())

            if response.status_code == 200:
                result = response.json()
                return result["data"]
            else:
                raise Exception(f"Payment verification failed: {response.text}")

        except Exception as e:
            raise Exception(f"Failed to verify payment: {str(e)}")

    @staticmethod
    def create_subscription_plan(tier: "PremiumTier", billing_cycle: str) -> str:
        """Create subscription plan on Paystack"""
        try:
            url = f"{PaymentService.PAYSTACK_BASE_URL}/plan"

            # Calculate amount and interval
            if billing_cycle == "monthly":
                amount = int(tier.monthly_price * 100)
                interval = "monthly"
            else:
                amount = int(tier.annual_price * 100)
                interval = "annually"

            data = {
                "name": f"{tier.name} - {billing_cycle.title()}",
                "amount": amount,
                "interval": interval,
                "currency": "GHS",
                "description": f"{tier.description} - {billing_cycle} billing",
                "send_invoices": True,
                "send_sms": True,
            }

            response = requests.post(
                url, headers=PaymentService.get_paystack_headers(), json=data
            )

            if response.status_code == 200 or response.status_code == 201:
                result = response.json()
                return result["data"]["plan_code"]
            else:
                raise Exception(f"Plan creation failed: {response.text}")

        except Exception as e:
            raise Exception(f"Failed to create subscription plan: {str(e)}")

    @staticmethod
    def create_subscription(
        user: User, tier_id: int, billing_cycle: str, authorization_code: str
    ) -> "PremiumSubscription":
        """Create premium subscription for user using Paystack"""
        try:
            tier = PremiumTier.objects.get(id=tier_id)

            # Get or create customer
            if (
                not hasattr(user.profile, "paystack_customer_code")
                or not user.profile.paystack_customer_code
            ):
                customer_code = PaymentService.create_paystack_customer(user)
            else:
                customer_code = user.profile.paystack_customer_code

            # Create or get subscription plan
            plan_code = PaymentService.create_subscription_plan(tier, billing_cycle)

            # Create subscription on Paystack
            url = f"{PaymentService.PAYSTACK_BASE_URL}/subscription"

            data = {
                "customer": customer_code,
                "plan": plan_code,
                "authorization": authorization_code,
                "start_date": timezone.now().isoformat(),
            }

            response = requests.post(
                url, headers=PaymentService.get_paystack_headers(), json=data
            )

            if response.status_code == 200 or response.status_code == 201:
                result = response.json()
                paystack_subscription = result["data"]

                # Calculate end date
                if billing_cycle == "monthly":
                    end_date = timezone.now() + timedelta(days=30)
                else:
                    end_date = timezone.now() + timedelta(days=365)

                # Create or update subscription in database
                subscription, created = PremiumSubscription.objects.update_or_create(
                    user=user,
                    defaults={
                        "tier": tier,
                        "billing_cycle": billing_cycle,
                        "status": "active",
                        "end_date": end_date,
                        "paystack_subscription_code": paystack_subscription[
                            "subscription_code"
                        ],
                        "paystack_customer_code": customer_code,
                    },
                )

                # Update user premium features
                PaymentService.activate_premium_features(user)

                return subscription
            else:
                raise Exception(f"Subscription creation failed: {response.text}")

        except Exception as e:
            raise Exception(f"Failed to create subscription: {str(e)}")

    @staticmethod
    def cancel_subscription(user: User) -> bool:
        """Cancel user's premium subscription"""
        try:
            subscription = user.premium_subscription

            if (
                hasattr(subscription, "paystack_subscription_code")
                and subscription.paystack_subscription_code
            ):
                url = f"{PaymentService.PAYSTACK_BASE_URL}/subscription/disable"

                data = {
                    "code": subscription.paystack_subscription_code,
                    "token": subscription.paystack_subscription_code,  # Email token for validation
                }

                response = requests.post(
                    url, headers=PaymentService.get_paystack_headers(), json=data
                )

                if response.status_code == 200:
                    subscription.auto_renew = False
                    subscription.status = "cancelled"
                    subscription.save()
                    return True
                else:
                    print(f"Paystack cancellation failed: {response.text}")

            # Fallback: just update local status
            subscription.auto_renew = False
            subscription.status = "cancelled"
            subscription.save()
            return True

        except Exception as e:
            print(f"Failed to cancel subscription: {e}")
            return False

    @staticmethod
    def handle_webhook(payload: dict) -> bool:
        """Handle Paystack webhook events"""
        try:
            event = payload.get("event")
            data = payload.get("data", {})

            if event == "charge.success":
                # Handle successful payment
                reference = data.get("reference")
                customer_email = data.get("customer", {}).get("email")

                if reference and customer_email:
                    try:
                        user = User.objects.get(email=customer_email)
                        # Process successful payment
                        PaymentService._process_successful_payment(user, data)
                    except User.DoesNotExist:
                        print(f"User not found for email: {customer_email}")

            elif event == "subscription.create":
                # Handle subscription creation
                customer_code = data.get("customer", {}).get("customer_code")
                if customer_code:
                    try:
                        profile = UserProfile.objects.get(
                            paystack_customer_code=customer_code
                        )
                        # Update subscription status
                        if hasattr(profile.user, "premium_subscription"):
                            subscription = profile.user.premium_subscription
                            subscription.status = "active"
                            subscription.save()
                    except UserProfile.DoesNotExist:
                        print(f"Profile not found for customer code: {customer_code}")

            elif event in ["subscription.disable", "subscription.not_renew"]:
                # Handle subscription cancellation
                customer_code = data.get("customer", {}).get("customer_code")
                if customer_code:
                    try:
                        profile = UserProfile.objects.get(
                            paystack_customer_code=customer_code
                        )
                        if hasattr(profile.user, "premium_subscription"):
                            subscription = profile.user.premium_subscription
                            subscription.status = "cancelled"
                            subscription.auto_renew = False
                            subscription.save()
                    except UserProfile.DoesNotExist:
                        print(f"Profile not found for customer code: {customer_code}")

            return True

        except Exception as e:
            print(f"Webhook processing failed: {e}")
            return False

    @staticmethod
    def _process_successful_payment(user: User, payment_data: dict):
        """Process successful payment"""
        try:
            # Extract metadata
            metadata = payment_data.get("metadata", {})
            tier_name = metadata.get("tier_name")
            billing_cycle = metadata.get("billing_cycle")

            if tier_name and billing_cycle:
                # Find the tier
                tier = PremiumTier.objects.filter(name__icontains=tier_name).first()
                if tier:
                    # Create/update subscription
                    if billing_cycle == "monthly":
                        end_date = timezone.now() + timedelta(days=30)
                    else:
                        end_date = timezone.now() + timedelta(days=365)

                    subscription, created = (
                        PremiumSubscription.objects.update_or_create(
                            user=user,
                            defaults={
                                "tier": tier,
                                "billing_cycle": billing_cycle,
                                "status": "active",
                                "end_date": end_date,
                            },
                        )
                    )

                    # Activate premium features
                    PaymentService.activate_premium_features(user)

        except Exception as e:
            print(f"Payment processing failed: {e}")

    @staticmethod
    def activate_premium_features(user: User):
        """Activate premium features for user"""
        profile = user.profile

        # Mark user as premium
        profile.is_premium = True

        # Reset daily limits with premium benefits
        profile.super_likes_remaining = 5  # Premium users get more super likes
        profile.boosts_remaining = 3  # Premium users get more boosts
        profile.save()

    @staticmethod
    def get_mobile_money_providers() -> list:
        """Get supported mobile money providers in Ghana"""
        return [
            {"code": "mtn", "name": "MTN Mobile Money"},
            {"code": "vodafone", "name": "Vodafone Cash"},
            {"code": "airteltigo", "name": "AirtelTigo Money"},
        ]


class MatchingService:
    @staticmethod
    def get_potential_matches(user: User, limit: int = 20) -> List[User]:
        """Get potential matches for user based on preferences and filters"""
        user_profile = user.profile
        preferences = getattr(user, "preferences", None)

        # Base queryset - exclude self and already swiped users
        queryset = User.objects.select_related("profile").exclude(id=user.id)

        # Exclude users already swiped on
        swiped_user_ids = SwipeHistory.objects.filter(user=user).values_list(
            "swiped_user_id", flat=True
        )
        queryset = queryset.exclude(id__in=swiped_user_ids)

        # Apply user preferences if they exist
        if preferences:
            # Gender preference
            if preferences.interested_in != "both":
                queryset = queryset.filter(profile__gender=preferences.interested_in)

            # Age range
            queryset = queryset.filter(
                profile__age__gte=preferences.min_age,
                profile__age__lte=preferences.max_age,
            )

        # Exclude users who don't want to be shown
        queryset = queryset.filter(profile__show_me_on_app=True).exclude(
            profile__incognito_mode=True
        )

        # Prioritize users with similar interests
        queryset = queryset.annotate(
            has_mutual_interests=Exists(
                UserInterest.objects.filter(
                    user=OuterRef("pk"),
                    interest__in=UserInterest.objects.filter(user=user).values(
                        "interest"
                    ),
                )
            )
        ).order_by(
            "-has_mutual_interests", "?"
        )  # Random order with mutual interests first

        return list(queryset[:limit])

    @staticmethod
    def create_like(
        liker: User, liked_user: User, like_type: str = "regular"
    ) -> tuple[Like, bool]:
        """Create a like and check for match"""
        like, created = Like.objects.get_or_create(
            liker=liker, liked_user=liked_user, defaults={"like_type": like_type}
        )

        is_match = False
        if created:
            # Check for mutual like
            mutual_like = Like.objects.filter(
                liker=liked_user, liked_user=liker
            ).first()

            if mutual_like:
                # Create match
                match = MatchingService.create_match(liker, liked_user)

                # Update likes to reflect match
                like.is_match = True
                mutual_like.is_match = True
                like.save()
                mutual_like.save()

                is_match = True

                # Send notifications
                NotificationService.create_match_notification(liker, liked_user)
                EmailService.send_match_notification(liker, liked_user)

        return like, is_match

    @staticmethod
    def create_match(user1: User, user2: User) -> Match:
        """Create a match between two users"""
        # Ensure consistent ordering (smaller ID first)
        if user1.id > user2.id:
            user1, user2 = user2, user1

        match, created = Match.objects.get_or_create(
            user1=user1, user2=user2, defaults={"is_active": True}
        )

        return match

    @staticmethod
    def are_matched(user1: User, user2: User) -> bool:
        """Check if two users are matched"""
        return Match.objects.filter(
            Q(user1=user1, user2=user2) | Q(user1=user2, user2=user1), is_active=True
        ).exists()

    @staticmethod
    def get_user_matches(user: User) -> List[Match]:
        """Get all active matches for a user"""
        return (
            Match.objects.filter(Q(user1=user) | Q(user2=user), is_active=True)
            .select_related("user1__profile", "user2__profile")
            .order_by("-created_at")
        )

    @staticmethod
    def get_user_conversations(user: User) -> List[Dict[str, Any]]:
        """Get conversation data for user's matches"""
        matches = MatchingService.get_user_matches(user)
        conversations = []

        for match in matches:
            other_user = match.user2 if match.user1 == user else match.user1

            # Get last message
            last_message = (
                Message.objects.filter(
                    Q(sender=user, recipient=other_user)
                    | Q(sender=other_user, recipient=user)
                )
                .order_by("-timestamp")
                .first()
            )

            # Get unread count
            unread_count = Message.objects.filter(
                sender=other_user, recipient=user, is_read=False
            ).count()

            conversations.append(
                {
                    "match_id": match.id,
                    "other_user": {
                        "id": other_user.id,
                        "username": other_user.username,
                        "profile_picture": (
                            other_user.profile.profile_picture.url
                            if other_user.profile.profile_picture
                            else None
                        ),
                        "age": other_user.profile.age,
                    },
                    "last_message": (
                        {
                            "content": last_message.content if last_message else None,
                            "timestamp": (
                                last_message.timestamp
                                if last_message
                                else match.created_at
                            ),
                            "is_from_me": (
                                last_message.sender == user if last_message else False
                            ),
                        }
                        if last_message
                        else None
                    ),
                    "unread_count": unread_count,
                    "match_date": match.created_at,
                }
            )

        # Sort by last message timestamp
        conversations.sort(
            key=lambda x: (
                x["last_message"]["timestamp"] if x["last_message"] else x["match_date"]
            ),
            reverse=True,
        )
        return conversations

    @staticmethod
    def calculate_compatibility_score(user1: User, user2: User) -> int:
        """Calculate compatibility percentage between two users"""
        score = 0
        total_factors = 0

        # Age compatibility (closer ages = higher score)
        age_diff = abs(user1.profile.age - user2.profile.age)
        # Lose 5 points per year difference
        age_score = max(0, 100 - (age_diff * 5))
        score += age_score
        total_factors += 1

        # University compatibility
        if user1.profile.university == user2.profile.university:
            score += 100
        else:
            score += 60  # Different universities still get some points
        total_factors += 1

        # Interest compatibility
        user1_interests = set(
            UserInterest.objects.filter(user=user1).values_list(
                "interest_id", flat=True
            )
        )
        user2_interests = set(
            UserInterest.objects.filter(user=user2).values_list(
                "interest_id", flat=True
            )
        )

        if user1_interests and user2_interests:
            common_interests = len(user1_interests & user2_interests)
            total_interests = len(user1_interests | user2_interests)
            interest_score = (
                (common_interests / total_interests) * 100
                if total_interests > 0
                else 50
            )
            score += interest_score
            total_factors += 1

        return int(score / total_factors) if total_factors > 0 else 75


class NotificationService:
    @staticmethod
    def create_notification(
        user: User, type: str, title: str, message: str, data: Dict = None
    ) -> Notification:
        """Create a notification for user"""
        return Notification.objects.create(
            user=user, type=type, title=title, message=message, data=data or {}
        )

    @staticmethod
    def create_match_notification(user1: User, user2: User):
        """Create match notifications for both users"""
        NotificationService.create_notification(
            user=user1,
            type="match",
            title="It's a Match! 💕",
            message=f"You and {user2.username} liked each other!",
            data={"other_user_id": user2.id},
        )

        NotificationService.create_notification(
            user=user2,
            type="match",
            title="It's a Match! 💕",
            message=f"You and {user1.username} liked each other!",
            data={"other_user_id": user1.id},
        )

    @staticmethod
    def create_like_notification(liker: User, liked_user: User, like_type: str):
        """Create like notification"""
        title = (
            "Someone Super Liked You! ⭐"
            if like_type == "super"
            else "Someone Liked You! 💖"
        )
        message = f"{liker.username} {'super ' if like_type == 'super' else ''}liked your profile!"

        NotificationService.create_notification(
            user=liked_user,
            type="super_like" if like_type == "super" else "like",
            title=title,
            message=message,
            data={"liker_id": liker.id},
        )

    @staticmethod
    def create_message_notification(
        sender: User, recipient: User, message_content: str
    ):
        """Create message notification"""
        preview = (
            message_content[:50] + "..."
            if len(message_content) > 50
            else message_content
        )

        NotificationService.create_notification(
            user=recipient,
            type="message",
            title=f"Message from {sender.username}",
            message=preview,
            data={"sender_id": sender.id},
        )


class ProfileService:
    @staticmethod
    def boost_profile(user: User) -> ProfileBoost:
        """Boost user's profile for 30 minutes"""
        # Check if user can boost
        if not user.profile.is_premium and user.profile.boosts_remaining <= 0:
            raise Exception("No boosts remaining")

        # Check for active boost
        active_boost = ProfileBoost.objects.filter(
            user=user, end_time__gt=timezone.now(), is_active=True
        ).first()

        if active_boost:
            raise Exception("Profile boost already active")

        # Create boost
        boost = ProfileBoost.objects.create(
            user=user, end_time=timezone.now() + timedelta(minutes=30)
        )

        # Decrement boosts for non-premium users
        if not user.profile.is_premium:
            user.profile.boosts_remaining = max(0, user.profile.boosts_remaining - 1)
            user.profile.save()

        return boost

    @staticmethod
    def update_location(
        user: User, latitude: float, longitude: float, city: str = "", country: str = ""
    ):
        """Update user's location"""
        from profiles.models import UserLocation

        location, created = UserLocation.objects.get_or_create(
            user=user,
            defaults={
                "latitude": latitude,
                "longitude": longitude,
                "city": city,
                "country": country,
            },
        )

        if not created:
            location.latitude = latitude
            location.longitude = longitude
            location.city = city
            location.country = country
            location.save()

    @staticmethod
    def calculate_distance(user1: User, user2: User) -> Optional[float]:
        """Calculate distance between two users in kilometers"""
        try:
            loc1 = user1.location
            loc2 = user2.location

            if not (
                loc1.latitude and loc1.longitude and loc2.latitude and loc2.longitude
            ):
                return None

            # Haversine formula
            lat1, lon1 = float(loc1.latitude), float(loc1.longitude)
            lat2, lon2 = float(loc2.latitude), float(loc2.longitude)

            R = 6371  # Earth's radius in kilometers

            dlat = math.radians(lat2 - lat1)
            dlon = math.radians(lon2 - lon1)

            a = (
                math.sin(dlat / 2) ** 2
                + math.cos(math.radians(lat1))
                * math.cos(math.radians(lat2))
                * math.sin(dlon / 2) ** 2
            )

            c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
            distance = R * c

            return round(distance, 1)

        except:
            return None


class SwipeService:
    @staticmethod
    def record_swipe(user: User, swiped_user: User, action: str):
        """Record user's swipe action"""
        SwipeHistory.objects.get_or_create(
            user=user, swiped_user=swiped_user, defaults={"action": action}
        )

    @staticmethod
    def can_user_swipe(user: User) -> tuple[bool, str]:
        """Check if user can perform more swipes"""
        profile = user.profile

        # Reset daily count if it's a new day
        if profile.last_swipe_reset < date.today():
            profile.daily_swipes_count = 0
            profile.last_swipe_reset = date.today()
            profile.save()

        # Premium users have unlimited swipes
        if profile.is_premium:
            return True, "unlimited"

        # Free users limited to 50 swipes per day
        if profile.daily_swipes_count >= 50:
            return (
                False,
                "Daily swipe limit reached. Upgrade to premium for unlimited swipes.",
            )

        remaining = 50 - profile.daily_swipes_count
        return True, f"{remaining} swipes remaining today"

    @staticmethod
    def increment_swipe_count(user: User):
        """Increment user's daily swipe count"""
        if not user.profile.is_premium:
            user.profile.daily_swipes_count += 1
            user.profile.save()
