import logging
from datetime import timedelta
from django.conf import settings

from django.utils import timezone
from matchmaking.models import Like, Match, SwipeHistory, UserPreferences
from messaging.models import Message
from notifications.models import Notification
from profiles.models import (
    BlockedUser,
    Interest,
    Photo,
    ProfileBoost,
    UserInterest,
    UserLocation,
    UserProfile,
)
from profiles.serializers import BasicUserSerializer

logger = logging.getLogger(__name__)


from typing import List, Optional, Dict, Any
import math, random, string, smtplib, logging, ssl, json, requests
from datetime import timedelta, date
from decimal import Decimal
from django.utils import timezone
from django.db.models import Q, Exists, OuterRef, Count
from django.conf import settings
from django.contrib.auth.models import User
from django.core.mail import send_mail, EmailMultiAlternatives
from django.db import transaction
from payment.models import PremiumSubscription, PremiumTier, Payment
from common.premium import PremiumFeatures
from authentication.models import EmailVerification
from django.db.models.functions import Random


class EmailService:
    BRAND_COLOR = "#ec4899"
    logger = logging.getLogger("django.mail")

    @staticmethod
    def _get_from_email() -> str:
        """Resolve the sender email address"""
        return (
            getattr(settings, "DEFAULT_FROM_EMAIL", "")
            or getattr(settings, "EMAIL_HOST_USER", "")
            or "noreply@flirts.com"
        )

    @staticmethod
    def _test_smtp_connection():
        """Test SMTP connection once (SSL or TLS aware)"""
        try:
            if getattr(settings, "EMAIL_USE_SSL", False):
                server = smtplib.SMTP_SSL(
                    settings.EMAIL_HOST, settings.EMAIL_PORT, timeout=20
                )
            else:
                server = smtplib.SMTP(
                    settings.EMAIL_HOST, settings.EMAIL_PORT, timeout=20
                )
                if getattr(settings, "EMAIL_USE_TLS", False):
                    context = ssl.create_default_context()
                    server.starttls(context=context)
                    server.ehlo()

            server.login(settings.EMAIL_HOST_USER, settings.EMAIL_HOST_PASSWORD)
            server.quit()
            logger.info("✅ SMTP connection OK")
        except Exception as e:
            logger.info("❌ SMTP connection test failed:", e)
            raise

    @staticmethod
    def _send_html_email(subject: str, to: str, text: str, html: str):
        """Send email with HTML fallback"""
        email = EmailMultiAlternatives(
            subject=subject,
            body=text,
            from_email=EmailService._get_from_email(),
            to=[to],
        )
        email.attach_alternative(html, "text/html")
        email.send(fail_silently=False)

    @staticmethod
    def send_verification_email(user: User) -> bool:
        otp = "".join(random.choices(string.digits, k=6))
        expires_at = timezone.now() + timedelta(minutes=5)

        try:
            # Don’t spam test calls — run only on failure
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
            <html><body style="font-family:Arial,sans-serif;background:#f9fafb;padding:30px;">
            <div style="max-width:500px;margin:auto;background:white;border-radius:10px;
            box-shadow:0 3px 8px rgba(0,0,0,0.1);overflow:hidden;">
            <div style="background:{EmailService.BRAND_COLOR};color:white;padding:18px;">
            <h2>Flirts Email Verification</h2></div>
            <div style="padding:24px;color:#333;">
            <p>Hi <strong>{user.username}</strong>,</p>
            <p>Welcome to <b>Flirts</b> 🎉 Use the code below to verify your email address:</p>
            <div style="text-align:center;font-size:30px;color:{EmailService.BRAND_COLOR};
            font-weight:bold;letter-spacing:4px;">{otp}</div>
            <p>This code expires in <strong>5 minutes</strong>.</p>
            <p style="font-size:13px;color:#888;">If you didn't sign up, you can ignore this email.</p>
            </div>
            <div style="background:#f3f4f6;text-align:center;padding:12px;font-size:12px;color:#777;">
            © {timezone.now().year} Flirts — All rights reserved.
            </div></div></body></html>
            """

            EmailService._send_html_email(subject, user.email, text_message, html_body)
            EmailService.logger.info(f"Verification email sent to {user.email}")
            return True

        except Exception as e:
            EmailService.logger.error(f"Email failed: {e}", exc_info=True)
            EmailVerification.objects.filter(user=user).delete()
            return False

    @staticmethod
    def send_password_reset_email(user: User, reset_url: str) -> bool:
        try:
            subject = "Reset Your Password - Flirts"
            text_message = f"Reset your Flirts password using this link: {reset_url}"
            html_body = f"""
            <html><body style="font-family:Arial,sans-serif;background:#f9fafb;padding:30px;">
            <div style="max-width:500px;margin:auto;background:white;border-radius:10px;
            box-shadow:0 2px 8px rgba(0,0,0,0.1);overflow:hidden;">
            <div style="background:{EmailService.BRAND_COLOR};color:white;padding:18px;">
            <h2>Password Reset Request</h2></div>
            <div style="padding:24px;color:#333;">
            <p>Hi <strong>{user.username}</strong>,</p>
            <p>Click the button below to reset your password:</p>
            <p style="text-align:center;margin:30px 0;">
            <a href="{reset_url}" style="background:{EmailService.BRAND_COLOR};
            color:white;padding:12px 20px;text-decoration:none;border-radius:6px;">Reset Password</a>
            </p><p>If you didn’t request this, ignore this email.</p></div>
            <div style="background:#f3f4f6;text-align:center;padding:12px;font-size:12px;color:#777;">
            © {timezone.now().year} Flirts — All rights reserved.
            </div></div></body></html>
            """
            EmailService._send_html_email(subject, user.email, text_message, html_body)
            return True
        except Exception as e:
            logging.error(f"Password reset email failed: {e}", exc_info=True)
            return False

    @staticmethod
    def send_match_notification(user1: User, user2: User) -> bool:
        try:
            subject = "It’s a Match! 💕"
            for user, other in [(user1, user2), (user2, user1)]:
                text = f"Hey {user.username}, you and {other.username} just matched on Flirts!"
                html = f"""
                <html><body style="font-family:Arial,sans-serif;background:#f9fafb;padding:30px;">
                <div style="max-width:500px;margin:auto;background:white;border-radius:10px;
                box-shadow:0 2px 8px rgba(0,0,0,0.1);overflow:hidden;">
                <div style="background:{EmailService.BRAND_COLOR};color:white;padding:18px;">
                <h2>It’s a Match! 💕</h2></div>
                <div style="padding:24px;color:#333;">
                <p>Hey <strong>{user.username}</strong>,</p>
                <p>You and <strong>{other.username}</strong> liked each other on <b>Flirts</b>!</p>
                <p style="text-align:center;margin:30px 0;">
                <a href="https://flirts.app/session" style="background:{EmailService.BRAND_COLOR};
                color:white;padding:12px 20px;text-decoration:none;border-radius:6px;">Start Chatting</a>
                </p><p style="font-size:13px;color:#888;">Don’t keep them waiting 😉</p>
                </div><div style="background:#f3f4f6;text-align:center;padding:12px;
                font-size:12px;color:#777;">© {timezone.now().year} Flirts — All rights reserved.</div>
                </div></body></html>
                """
                EmailService._send_html_email(subject, user.email, text, html)
            return True
        except Exception as e:
            logging.error(f"Match email failed: {e}", exc_info=True)
            return False


class PaymentService:
    PAYSTACK_BASE_URL = "https://api.paystack.co"

    @staticmethod
    def get_paystack_headers():
        return {
            "Authorization": f"Bearer {settings.PAYSTACK_SECRET_KEY}",
            "Content-Type": "application/json",
        }

    @staticmethod
    def create_paystack_customer(user: User) -> str:
        url = f"{PaymentService.PAYSTACK_BASE_URL}/customer"
        data = {
            "email": user.email,
            "first_name": user.first_name or user.username,
            "last_name": user.last_name or "",
            "phone": getattr(user.profile, "phone_number", ""),
            "metadata": {"user_id": user.id, "username": user.username},
        }

        res = requests.post(
            url, headers=PaymentService.get_paystack_headers(), json=data
        )
        if res.ok:
            result = res.json()
            code = result["data"]["customer_code"]
            user.profile.paystack_customer_code = code
            user.profile.save(update_fields=["paystack_customer_code"])
            return code
        raise Exception(f"Paystack customer creation failed: {res.text}")

    @staticmethod
    def initialize_payment(
        user: User,
        amount: Decimal,
        tier_name: str,
        billing_cycle: str,
        payment_method: str | None = None,
        extra_metadata: dict | None = None,
        override_email: str | None = None,
    ):
        email = (
            (override_email or "").strip()
            or (getattr(user, "email", None) or "").strip()
            or (getattr(getattr(user, "profile", None), "email", None) or "").strip()
        )
        if not email or "@" not in email:
            raise ValueError(f"Invalid email for user {user.id}: {email}")
        else:
            if not getattr(user, "email", None):
                try:
                    user.email = email
                    user.save(update_fields=["email"])
                except Exception:
                    pass
        channels = {
            "card": ["card"],
            "bank_transfer": ["bank_transfer"],
            "mtn_momo": ["mobile_money"],
            "vodafone_cash": ["mobile_money"],
            "airteltigo_money": ["mobile_money"],
        }

        selected_channels = channels.get(
            payment_method, ["card", "mobile_money", "bank_transfer"]
        )

        payload = {
            "email": email,
            "amount": int(amount * 100),
            "currency": "GHS",
            "callback_url": f"{settings.FRONTEND_URL}/payment/callback",
            "metadata": {
                "user_id": user.id,
                "tier_name": tier_name,
                "billing_cycle": billing_cycle,
                "payment_method": payment_method,
            },
            "channels": selected_channels,
        }
        if extra_metadata:
            try:
                payload["metadata"].update(extra_metadata)
            except Exception:
                payload["metadata"] = {
                    **(payload.get("metadata") or {}),
                    **extra_metadata,
                }

        res = requests.post(
            f"{PaymentService.PAYSTACK_BASE_URL}/transaction/initialize",
            headers=PaymentService.get_paystack_headers(),
            json=payload,
        )
        if res.ok:
            return res.json()["data"]
        raise Exception(f"Payment initialization failed: {res.text}")

    @staticmethod
    def verify_payment(reference: str):
        res = requests.get(
            f"{PaymentService.PAYSTACK_BASE_URL}/transaction/verify/{reference}",
            headers=PaymentService.get_paystack_headers(),
        )
        if res.ok:
            return res.json()["data"]
        raise Exception(f"Verification failed: {res.text}")

    # ----------------------------
    # 🔹 Create or renew subscription
    # ----------------------------
    @staticmethod
    def create_subscription(
        user: User,
        tier_id: int,
        payment_method_id: str | None,
        billing_cycle: str,
        override_email: str | None = None,
    ):
        """Create or renew a premium subscription and initialize payment."""
        tier = PremiumTier.objects.get(id=tier_id)
        amount = tier.get_price(billing_cycle)

        try:
            payment_method = (
                payment_method_id.split(":")[0] if payment_method_id else "paystack"
            )

            # Initialize payment with Paystack
            payment_data = PaymentService.initialize_payment(
                user=user,
                amount=amount,
                tier_name=tier.name,
                billing_cycle=billing_cycle,
                payment_method=payment_method,
                override_email=override_email,
            )

            # Subscription duration
            start_date = timezone.now()
            end_date = start_date + timedelta(
                days=30 if billing_cycle == "monthly" else 365
            )

            # Avoid duplicate active subscription
            subscription, _ = PremiumSubscription.objects.update_or_create(
                user=user,
                defaults={
                    "tier": tier,
                    "billing_cycle": billing_cycle,
                    "status": "pending",
                    "start_date": start_date,
                    "end_date": end_date,
                    "paystack_subscription_code": None,
                    "paystack_customer_code": None,
                    "paystack_plan_code": None,
                },
            )

            # Create a payment record linked to this subscription
            Payment.objects.create(
                user=user,
                amount=amount,
                payment_method=payment_method,
                payment_type="subscription",
                status="initiated",
                paystack_reference=payment_data["reference"],
                metadata={
                    "billing_cycle": billing_cycle,
                    "tier_id": tier.id,
                    "tier_name": tier.name,
                },
                subscription=subscription,
            )

            logger.info(f"Subscription initialized for user {user.id} — {tier.name}")
            return {
                "authorization_url": payment_data["authorization_url"],
                "reference": payment_data["reference"],
                "subscription_id": subscription.id,
                "amount": amount,
                "amount_kobo": int(amount * 100),
            }

        except Exception as e:
            logger.error(f"Failed to create subscription: {e}", exc_info=True)
            raise Exception(f"Subscription creation failed: {str(e)}")

    @staticmethod
    def cancel_subscription(user: User) -> bool:
        """Cancel an active premium subscription and disable auto-renew."""

        subscription = getattr(user, "premium_subscription", None)
        if not subscription:
            return False

        updated_fields = []

        if subscription.status != "cancelled":
            subscription.status = "cancelled"
            updated_fields.append("status")

        if subscription.auto_renew:
            subscription.auto_renew = False
            updated_fields.append("auto_renew")

        subscription.next_billing_date = None
        updated_fields.append("next_billing_date")

        # End access immediately
        subscription.end_date = timezone.now()
        updated_fields.append("end_date")

        subscription.save(update_fields=updated_fields)

        Payment.objects.filter(
            subscription=subscription,
            status__in=["initiated", "pending", "completed"],
        ).update(status="cancelled")

        profile = getattr(user, "profile", None)
        if profile:
            profile.boosts_remaining = 0
            profile.super_likes_remaining = max(profile.super_likes_remaining, 0)
            profile.save(update_fields=["boosts_remaining", "super_likes_remaining"])

        NotificationService.create_notification(
            user=user,
            type="premium_expired",
            title="Subscription cancelled",
            message="Premium benefits have been turned off.",
            data={"subscription_id": subscription.id},
        )

        logger.info("Premium subscription cancelled for user %s", user.id)
        return True

    @staticmethod
    def activate_premium_features(user: User):
        """Grant premium privileges after successful payment verification."""
        profile = user.profile
        profile.super_likes_remaining = max(profile.super_likes_remaining, 5)
        profile.boosts_remaining = max(profile.boosts_remaining, 3)
        profile.save(update_fields=["super_likes_remaining", "boosts_remaining"])

        # Activate subscription
        subscription = getattr(user, "premium_subscription", None)
        if subscription:
            subscription.status = "active"
            subscription.save(update_fields=["status"])

        logger.info(f"✅ Premium features activated for {user.username}")


# ============================================================
# 🔹 MATCHING / NOTIFICATION / PROFILE / SWIPE SERVICES
# ============================================================
class MatchingService:
    @staticmethod
    def get_potential_matches(
        user: User, limit: int = 20, filters: Optional[Dict[str, Any]] = None
    ) -> List[User]:
        uprof = user.profile
        prefs = getattr(user, "preferences", None)
        qs = User.objects.select_related("profile").exclude(id=user.id)
        swiped_ids = SwipeHistory.objects.filter(user=user).values_list(
            "swiped_user_id", flat=True
        )
        qs = qs.exclude(id__in=swiped_ids)
        if prefs:
            if prefs.interested_in != "both":
                qs = qs.filter(profile__gender=prefs.interested_in)
            qs = qs.filter(
                profile__age__gte=prefs.min_age, profile__age__lte=prefs.max_age
            )
        qs = qs.filter(profile__show_me_on_app=True).exclude(
            profile__incognito_mode=True
        )
        # Apply optional advanced filters
        filters = filters or {}
        program = (filters.get("program") or "").strip()
        university = (filters.get("university") or "").strip()
        level = (filters.get("level") or "").strip()
        interests_raw = filters.get("interests")
        interest_names: list[str] = []
        if isinstance(interests_raw, str):
            interest_names = [s.strip() for s in interests_raw.split(",") if s.strip()]
        elif isinstance(interests_raw, list):
            interest_names = [str(s).strip() for s in interests_raw if str(s).strip()]

        if university:
            qs = qs.filter(profile__university__icontains=university)
        if program:
            qs = qs.filter(profile__basic_information__icontains=program)
        if level:
            qs = qs.filter(profile__basic_information__icontains=level)
        if interest_names:
            qs = qs.filter(
                Exists(
                    UserInterest.objects.filter(
                        user=OuterRef("pk"), interest__name__in=interest_names
                    )
                )
            )
        qs = qs.annotate(
            has_mutual_interests=Exists(
                UserInterest.objects.filter(
                    user=OuterRef("pk"),
                    interest__in=UserInterest.objects.filter(user=user).values(
                        "interest"
                    ),
                )
            )
        ).order_by("-has_mutual_interests", Random())
        return list(qs[:limit])

    @staticmethod
    def get_user_conversations(user: User):
        """Get all conversations for a user based on their matches"""
        matches = list(
            Match.objects.filter(Q(user1=user) | Q(user2=user), is_active=True)
            .select_related("user1__profile", "user2__profile")
            .order_by("-created_at")
        )

        if not matches:
            return []

        conversations = []
        match_lookup = {}
        other_user_ids = set()

        for match in matches:
            other_user = match.user2 if match.user1_id == user.id else match.user1
            other_user_ids.add(other_user.id)
            match_lookup[other_user.id] = match

        blocked_user_ids = set(
            BlockedUser.objects.filter(blocker=user).values_list(
                "blocked_user_id", flat=True
            )
        )
        blocked_me_ids = set(
            BlockedUser.objects.filter(blocked_user=user).values_list(
                "blocker_id", flat=True
            )
        )

        if not other_user_ids:
            return []

        message_queryset = (
            Message.objects.filter(
                Q(sender=user, recipient_id__in=other_user_ids)
                | Q(recipient=user, sender_id__in=other_user_ids)
            )
            .select_related("sender", "recipient")
            .order_by("-timestamp")
        )

        last_message_by_user = {}
        for message in message_queryset:
            other_id = (
                message.recipient_id
                if message.sender_id == user.id
                else message.sender_id
            )
            if other_id in other_user_ids and other_id not in last_message_by_user:
                last_message_by_user[other_id] = message
            if len(last_message_by_user) == len(other_user_ids):
                break

        unread_counts = {
            row["sender_id"]: row["total"]
            for row in Message.objects.filter(
                recipient=user,
                sender_id__in=other_user_ids,
                is_read=False,
            )
            .values("sender_id")
            .annotate(total=Count("id"))
        }

        for other_id in other_user_ids:
            match = match_lookup.get(other_id)
            if not match:
                continue
            other_user = match.user2 if match.user1_id == user.id else match.user1
            last_message = last_message_by_user.get(other_id)

            other_user_payload = BasicUserSerializer(
                other_user, context={"request": None}
            ).data

            conversations.append(
                {
                    "match_id": match.id,
                    "match_date": match.created_at,
                    "other_user": other_user_payload,
                    "last_message": (
                        {
                            "content": last_message.content if last_message else None,
                            "created_at": (
                                last_message.timestamp if last_message else None
                            ),
                            "timestamp": (
                                last_message.timestamp if last_message else None
                            ),
                            "is_read": last_message.is_read if last_message else None,
                            "is_from_me": (
                                last_message.sender_id == user.id
                                if last_message
                                else None
                            ),
                        }
                        if last_message
                        else None
                    ),
                    "is_blocked_by_me": other_id in blocked_user_ids,
                    "has_blocked_me": other_id in blocked_me_ids,
                    "unread_count": unread_counts.get(other_id, 0),
                }
            )

        return sorted(
            conversations,
            key=lambda x: (
                x["last_message"]["created_at"]
                if x["last_message"]
                else x["match_date"]
            ),
            reverse=True,
        )

    @staticmethod
    def create_like(liker: User, liked_user: User, like_type="regular"):
        like, created = Like.objects.get_or_create(
            liker=liker, liked_user=liked_user, defaults={"like_type": like_type}
        )
        if not created:
            return like, False
        mutual = Like.objects.filter(liker=liked_user, liked_user=liker).first()
        if mutual:
            MatchingService.create_match(liker, liked_user)
            like.is_match = mutual.is_match = True
            like.save()
            mutual.save()
            NotificationService.create_match_notification(liker, liked_user)
            EmailService.send_match_notification(liker, liked_user)
            return like, True
        return like, False

    @staticmethod
    def create_match(u1: User, u2: User):
        if u1.id > u2.id:
            u1, u2 = u2, u1
        match, _ = Match.objects.get_or_create(
            user1=u1, user2=u2, defaults={"is_active": True}
        )
        return match

    @staticmethod
    def are_matched(user_a: User, user_b: User) -> bool:
        return Match.objects.filter(
            Q(user1=user_a, user2=user_b) | Q(user1=user_b, user2=user_a),
            is_active=True,
        ).exists()


class NotificationService:
    @staticmethod
    def create_notification(user, type, title, message, data=None):
        return Notification.objects.create(
            user=user, type=type, title=title, message=message, data=data or {}
        )

    @staticmethod
    def create_match_notification(u1, u2):
        for a, b in [(u1, u2), (u2, u1)]:
            NotificationService.create_notification(
                user=a,
                type="match",
                title="It's a Match! 💕",
                message=f"You and {b.username} liked each other!",
                data={"other_user_id": b.id},
            )

    @staticmethod
    def create_like_notification(
        liker: User, liked_user: User, like_type: str = "regular"
    ):
        notification_type = "super_like" if like_type == "super" else "like"
        title = (
            "Someone super liked you!" if like_type == "super" else "New like received"
        )
        message = (
            f"{liker.username} sent you a super like! Open Flirts to see if it's a match."
            if like_type == "super"
            else f"{liker.username} liked your profile. Swipe back to match!"
        )

        NotificationService.create_notification(
            user=liked_user,
            type=notification_type,
            title=title,
            message=message,
            data={"liker_id": liker.id, "like_type": like_type},
        )

    @staticmethod
    def create_message_notification(sender: User, recipient: User, content: str | None):
        snippet = (content or "").strip()
        if len(snippet) > 140:
            snippet = f"{snippet[:137]}…"
        if not snippet:
            snippet = "Sent an attachment."

        match = Match.objects.filter(
            Q(user1=sender, user2=recipient) | Q(user1=recipient, user2=sender),
            is_active=True,
        ).first()

        NotificationService.create_notification(
            user=recipient,
            type="message",
            title=f"New message from {sender.username}",
            message=snippet,
            data={
                "sender_id": sender.id,
                "match_id": match.id if match else None,
            },
        )

    @staticmethod
    def create_read_receipt_notification(reader: User, other_user: User):
        try:
            NotificationService.create_notification(
                user=other_user,
                type="read_receipt",
                title="Messages read",
                message=f"{reader.username} saw your messages",
                data={"reader_id": reader.id},
            )
        except Exception:
            # Do not raise read receipt errors
            pass


class ProfileService:
    @staticmethod
    def boost_profile(user):
        if user.profile.boosts_remaining <= 0:
            if user.profile.is_premium:
                raise Exception("You have used all your boosts for now.")
            raise Exception("No boosts remaining")
        active = ProfileBoost.objects.filter(
            user=user, end_time__gt=timezone.now(), is_active=True
        ).first()
        if active:
            raise Exception("Profile boost already active")
        boost = ProfileBoost.objects.create(
            user=user, end_time=timezone.now() + timedelta(minutes=30)
        )
        user.profile.boosts_remaining = max(0, user.profile.boosts_remaining - 1)
        user.profile.save(update_fields=["boosts_remaining"])
        return boost


class SwipeService:
    @staticmethod
    def record_swipe(user, swiped_user, action):
        SwipeHistory.objects.get_or_create(
            user=user, swiped_user=swiped_user, defaults={"action": action}
        )

    @staticmethod
    def can_user_swipe(user):
        p = user.profile
        if p.last_swipe_reset < date.today():
            p.daily_swipes_count = 0
            p.last_swipe_reset = date.today()
            p.save(update_fields=["daily_swipes_count", "last_swipe_reset"])

        if PremiumFeatures.has_unlimited_swipes(user):
            return True, "unlimited"

        daily_cap = PremiumFeatures.get_daily_swipe_cap(user)
        if daily_cap is None:
            return True, "unlimited"

        if p.daily_swipes_count >= daily_cap:
            return False, (
                f"Daily swipe limit reached ({daily_cap} per day). "
                "Upgrade your plan for more swipes."
            )

        remaining = max(daily_cap - p.daily_swipes_count, 0)
        return True, f"{remaining} swipes remaining today"

    @staticmethod
    @transaction.atomic
    def increment_swipe_count(user):
        if PremiumFeatures.has_unlimited_swipes(user):
            return

        daily_cap = PremiumFeatures.get_daily_swipe_cap(user)
        if daily_cap is None:
            return

        profile = user.profile
        profile.daily_swipes_count = min(profile.daily_swipes_count + 1, daily_cap)
        profile.save(update_fields=["daily_swipes_count"])
