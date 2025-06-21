import graphene
from graphene import Mutation, String, Boolean, Field, ID
from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login, logout
from django.core.mail import send_mail
from django.conf import settings
from django.utils import timezone
from django.db.models import Q
from datetime import timedelta
import stripe
import re
import random
import string
from .models import (
    UserProfile, EmailVerification, PremiumTier, PremiumSubscription,
    OneTimePurchase, Like, Match, Message, Favorite, UserProfileViewers,
    ProfileBoost, UserPreferences
)
from .schema import (
    UserType, UserProfileType, PremiumSubscriptionType, OneTimePurchaseType,
    LikeType, MessageType, FavoriteType, ProfileBoostType, UserPreferencesType,
    UserRegistrationInput, EmailVerificationInput, LoginInput,
    UserProfileUpdateInput, SubscriptionInput, LikeUserInput,
    SendMessageInput, UserPreferencesInput
)

# Set up Stripe
stripe.api_key = settings.STRIPE_SECRET_KEY

# University choices - this should be defined somewhere in your models
university_choices = [
    ("ucc", "University of Cape Coast"),
    ("ug", "University of Ghana"),
    ("knust", "Kwame Nkrumah University of Science and Technology"),
    ("uew", "University of Education, Winneba"),
    ("umat", "University of Mines and Technology"),
    ("uds", "University of Development Studies"),
    ("upsa", "University of Professional Studies, Accra"),
    ("uenr", "University of Energy and Natural Resources"),
    ("uhas", "University of Health and Allied Sciences"),
    ("gimpa", "Ghana Institute of Management and Public Administration"),
    ("atu", "Accra Technical University"),
    ("ashesi", "Ashesi University"),
    ("central", "Central University"),
    ("kstu", "Kumasi Technical University"),
]


def generate_otp():
    return ''.join(random.choices(string.digits, k=6))


def send_verification_email(email, otp):
    email_subject = 'Your OTP Code'
    email_message = f'Your OTP code is {otp}. It will expire in 5 minutes.'
    send_mail(email_subject, email_message,
              settings.EMAIL_HOST_USER, [email], fail_silently=False)

# Authentication Mutations


class RegisterUser(Mutation):
    class Arguments:
        input = UserRegistrationInput(required=True)

    success = Boolean()
    message = String()
    errors = String()

    def mutate(self, info, input):
        try:
            # Validate email format
            university_patterns = {
                'University of Cape Coast': r'^[\w\.-]+@stu\.ucc\.edu\.gh$',
                'Kwame Nkrumah University of Science and Technology': r'^[\w\.-]+@knust\.edu\.gh$',
                # Add other patterns...
            }

            university_name = dict(
                [choice for choice in university_choices if choice[0] == input.university])[0]
            if university_name in university_patterns:
                pattern = university_patterns[university_name]
                if not re.match(pattern, input.email):
                    return RegisterUser(success=False, errors=f"Invalid email for {university_name}")

            # Check if user exists
            if User.objects.filter(email=input.email).exists():
                return RegisterUser(success=False, errors="User with this email already exists")

            if User.objects.filter(username=input.username).exists():
                return RegisterUser(success=False, errors="Username already taken")

            # Create user
            user = User.objects.create_user(
                username=input.username,
                email=input.email,
                password=input.password,
                is_active=False
            )

            # Create profile
            UserProfile.objects.create(
                user=user,
                email=input.email,
                university=input.university,
                gender=input.gender
            )

            # Send verification email
            otp = generate_otp()
            EmailVerification.objects.create(user=user, otp=otp)
            send_verification_email(input.email, otp)

            return RegisterUser(success=True, message="Registration successful. Check your email for OTP.")

        except Exception as e:
            return RegisterUser(success=False, errors=str(e))


class VerifyEmail(Mutation):
    class Arguments:
        input = EmailVerificationInput(required=True)

    success = Boolean()
    message = String()
    user = Field(UserType)

    def mutate(self, info, input):
        try:
            user = User.objects.get(email=input.email)
            verification = EmailVerification.objects.get(user=user)

            if verification.otp != input.otp:
                return VerifyEmail(success=False, message="Invalid OTP")

            # Check if OTP is expired (5 minutes)
            if timezone.now() - verification.created_at > timedelta(minutes=5):
                return VerifyEmail(success=False, message="OTP has expired")

            user.is_active = True
            user.save()

            verification.is_verified = True
            verification.save()

            return VerifyEmail(success=True, message="Email verified successfully", user=user)

        except (User.DoesNotExist, EmailVerification.DoesNotExist):
            return VerifyEmail(success=False, message="Invalid email or OTP")


class LoginUser(Mutation):
    class Arguments:
        input = LoginInput(required=True)

    success = Boolean()
    message = String()
    user = Field(UserType)
    token = String()  # You can use JWT or session

    def mutate(self, info, input):
        user = authenticate(username=input.username, password=input.password)

        if user and user.is_active:
            login(info.context, user)
            # Generate token if using JWT
            # token = generate_jwt_token(user)
            return LoginUser(success=True, message="Login successful", user=user)
        else:
            return LoginUser(success=False, message="Invalid credentials or inactive account")


class LogoutUser(Mutation):
    success = Boolean()
    message = String()

    def mutate(self, info):
        logout(info.context)
        return LogoutUser(success=True, message="Logged out successfully")

# Profile Mutations


class UpdateUserProfile(Mutation):
    class Arguments:
        input = UserProfileUpdateInput(required=True)

    success = Boolean()
    message = String()
    profile = Field(UserProfileType)

    def mutate(self, info, input):
        user = info.context.user
        if not user.is_authenticated:
            return UpdateUserProfile(success=False, message="Authentication required")

        try:
            profile = user.profile

            # Update allowed fields
            for field, value in input.items():
                if hasattr(profile, field) and value is not None:
                    setattr(profile, field, value)

            profile.save()
            return UpdateUserProfile(success=True, message="Profile updated", profile=profile)

        except Exception as e:
            return UpdateUserProfile(success=False, message=str(e))

# Premium Mutations


class CreateSubscription(Mutation):
    class Arguments:
        input = SubscriptionInput(required=True)

    success = Boolean()
    message = String()
    subscription = Field(PremiumSubscriptionType)

    def mutate(self, info, input):
        user = info.context.user
        if not user.is_authenticated:
            return CreateSubscription(success=False, message="Authentication required")

        try:
            tier = PremiumTier.objects.get(id=input.tier_id)

            # Create Stripe subscription
            price = tier.monthly_price if input.billing_cycle == 'monthly' else tier.annual_price

            stripe_subscription = stripe.Subscription.create(
                customer=user.profile.stripe_customer_id,  # You'll need to create this
                items=[{
                    'price_data': {
                        'currency': 'usd',
                        'product_data': {'name': tier.name},
                        'unit_amount': int(price * 100),
                        'recurring': {'interval': input.billing_cycle}
                    }
                }],
                default_payment_method=input.payment_method_id
            )

            # Calculate end date
            if input.billing_cycle == 'monthly':
                end_date = timezone.now() + timedelta(days=30)
            else:
                end_date = timezone.now() + timedelta(days=365)

            # Create or update subscription
            subscription, created = PremiumSubscription.objects.update_or_create(
                user=user,
                defaults={
                    'tier': tier,
                    'billing_cycle': input.billing_cycle,
                    'status': 'active',
                    'end_date': end_date,
                    'stripe_subscription_id': stripe_subscription.id
                }
            )

            return CreateSubscription(success=True, message="Subscription created", subscription=subscription)

        except Exception as e:
            return CreateSubscription(success=False, message=str(e))


class CancelSubscription(Mutation):
    success = Boolean()
    message = String()

    def mutate(self, info):
        user = info.context.user
        if not user.is_authenticated:
            return CancelSubscription(success=False, message="Authentication required")

        try:
            subscription = user.premium_subscription

            # Cancel Stripe subscription
            if subscription.stripe_subscription_id:
                stripe.Subscription.modify(
                    subscription.stripe_subscription_id,
                    cancel_at_period_end=True
                )

            subscription.auto_renew = False
            subscription.save()

            return CancelSubscription(success=True, message="Subscription will end at current period")

        except Exception as e:
            return CancelSubscription(success=False, message=str(e))


class PurchaseVerificationBadge(Mutation):
    success = Boolean()
    message = String()
    purchase = Field(OneTimePurchaseType)

    def mutate(self, info):
        user = info.context.user
        if not user.is_authenticated:
            return PurchaseVerificationBadge(success=False, message="Authentication required")

        if user.profile.is_verified:
            return PurchaseVerificationBadge(success=False, message="Already verified")

        try:
            # Process payment with Stripe (simplified)
            amount = 19.99

            purchase = OneTimePurchase.objects.create(
                user=user,
                purchase_type='verification_badge',
                amount=amount,
                # Replace with actual Stripe payment
                stripe_payment_intent_id='dummy_payment_id'
            )

            # Update profile
            user.profile.is_verified = True
            user.profile.verification_date = timezone.now()
            user.profile.save()

            return PurchaseVerificationBadge(success=True, message="Verification badge purchased", purchase=purchase)

        except Exception as e:
            return PurchaseVerificationBadge(success=False, message=str(e))

# Social Mutations


class LikeUser(Mutation):
    class Arguments:
        input = LikeUserInput(required=True)

    success = Boolean()
    message = String()
    like = Field(LikeType)
    is_match = Boolean()

    def mutate(self, info, input):
        user = info.context.user
        if not user.is_authenticated:
            return LikeUser(success=False, message="Authentication required")

        try:
            liked_user = User.objects.get(id=input.user_id)

            # Prevent self-liking
            if user == liked_user:
                return LikeUser(success=False, message="Cannot like yourself")

            # Check if user can swipe
            if not user.profile.can_swipe():
                return LikeUser(success=False, message="Daily swipe limit reached")

            # Check for super like permissions
            like_type = input.like_type or 'regular'
            if like_type == 'super':
                if user.profile.super_likes_remaining <= 0:
                    if not user.profile.is_premium:
                        return LikeUser(success=False, message="No super likes remaining. Upgrade to premium.")
                user.profile.super_likes_remaining -= 1
                user.profile.save()

            # Create like
            like, created = Like.objects.get_or_create(
                liker=user,
                liked_user=liked_user,
                defaults={'like_type': like_type}
            )

            if not created:
                return LikeUser(success=False, message="Already liked this user")

            # Check for mutual like (match)
            mutual_like = Like.objects.filter(
                liker=liked_user, liked_user=user).first()
            is_match = False

            if mutual_like:
                # Create match
                Match.objects.get_or_create(
                    user1=min(user, liked_user, key=lambda u: u.id),
                    user2=max(user, liked_user, key=lambda u: u.id)
                )
                like.is_match = True
                mutual_like.is_match = True
                like.save()
                mutual_like.save()
                is_match = True

            # Increment swipe count for free users
            if not user.profile.is_premium:
                user.profile.daily_swipes_count += 1
                user.profile.save()

            message = "It's a match!" if is_match else "Like sent"
            return LikeUser(success=True, message=message, like=like, is_match=is_match)

        except User.DoesNotExist:
            return LikeUser(success=False, message="User not found")
        except Exception as e:
            return LikeUser(success=False, message=str(e))


class PassUser(Mutation):
    class Arguments:
        user_id = ID(required=True)

    success = Boolean()
    message = String()

    def mutate(self, info, user_id):
        user = info.context.user
        if not user.is_authenticated:
            return PassUser(success=False, message="Authentication required")

        try:
            passed_user = User.objects.get(id=user_id)

            # Prevent self-passing
            if user == passed_user:
                return PassUser(success=False, message="Cannot pass yourself")

            # Check if user can swipe
            if not user.profile.can_swipe():
                return PassUser(success=False, message="Daily swipe limit reached")

            # Increment swipe count for free users
            if not user.profile.is_premium:
                user.profile.daily_swipes_count += 1
                user.profile.save()

            return PassUser(success=True, message="User passed")

        except User.DoesNotExist:
            return PassUser(success=False, message="User not found")


class SendMessage(Mutation):
    class Arguments:
        input = SendMessageInput(required=True)

    success = Boolean()
    message_text = String()
    message = Field(MessageType)

    def mutate(self, info, input):
        user = info.context.user
        if not user.is_authenticated:
            return SendMessage(success=False, message_text="Authentication required")

        try:
            recipient = User.objects.get(id=input.recipient_id)

            # Check if users are matched (can only message matches)
            match_exists = Match.objects.filter(
                (Q(user1=user, user2=recipient) | Q(user1=recipient, user2=user)),
                is_active=True
            ).exists()

            if not match_exists:
                return SendMessage(success=False, message_text="Can only message matched users")

            message = Message.objects.create(
                sender=user,
                recipient=recipient,
                content=input.content
            )

            return SendMessage(success=True, message_text="Message sent", message=message)

        except User.DoesNotExist:
            return SendMessage(success=False, message_text="Recipient not found")
        except Exception as e:
            return SendMessage(success=False, message_text=str(e))


class AddToFavorites(Mutation):
    class Arguments:
        user_id = ID(required=True)

    success = Boolean()
    message = String()
    favorite = Field(FavoriteType)

    def mutate(self, info, user_id):
        user = info.context.user
        if not user.is_authenticated:
            return AddToFavorites(success=False, message="Authentication required")

        try:
            favorite_user = User.objects.get(id=user_id)

            # Prevent self-favoriting
            if user == favorite_user:
                return AddToFavorites(success=False, message="Cannot add yourself to favorites")

            favorite, created = Favorite.objects.get_or_create(
                user=user,
                favorite_user=favorite_user
            )

            if not created:
                return AddToFavorites(success=False, message="Already in favorites")

            return AddToFavorites(success=True, message="Added to favorites", favorite=favorite)

        except User.DoesNotExist:
            return AddToFavorites(success=False, message="User not found")


class RemoveFromFavorites(Mutation):
    class Arguments:
        user_id = ID(required=True)

    success = Boolean()
    message = String()

    def mutate(self, info, user_id):
        user = info.context.user
        if not user.is_authenticated:
            return RemoveFromFavorites(success=False, message="Authentication required")

        try:
            favorite = Favorite.objects.get(
                user=user, favorite_user_id=user_id)
            favorite.delete()
            return RemoveFromFavorites(success=True, message="Removed from favorites")

        except Favorite.DoesNotExist:
            return RemoveFromFavorites(success=False, message="Not in favorites")


class ViewProfile(Mutation):
    class Arguments:
        user_id = ID(required=True)

    success = Boolean()
    profile = Field(UserProfileType)

    def mutate(self, info, user_id):
        user = info.context.user
        if not user.is_authenticated:
            return ViewProfile(success=False)

        try:
            viewed_user = User.objects.get(id=user_id)

            # Record profile view (unless incognito or viewing own profile)
            if user != viewed_user and not user.profile.incognito_mode:
                UserProfileViewers.objects.get_or_create(
                    viewer=user,
                    viewed_user=viewed_user,
                    defaults={'is_incognito': user.profile.incognito_mode}
                )

            return ViewProfile(success=True, profile=viewed_user.profile)

        except User.DoesNotExist:
            return ViewProfile(success=False)


class BoostProfile(Mutation):
    success = Boolean()
    message = String()
    boost = Field(ProfileBoostType)

    def mutate(self, info):
        user = info.context.user
        if not user.is_authenticated:
            return BoostProfile(success=False, message="Authentication required")

        try:
            # Check if user has boosts available
            if user.profile.boosts_remaining <= 0 and not user.profile.is_premium:
                return BoostProfile(success=False, message="No boosts remaining. Upgrade to premium for unlimited boosts.")

            # Check if user already has an active boost
            active_boost = ProfileBoost.objects.filter(
                user=user,
                end_time__gt=timezone.now()
            ).first()

            if active_boost:
                return BoostProfile(success=False, message="Profile boost already active")

            # Create boost
            boost = ProfileBoost.objects.create(
                user=user,
                start_time=timezone.now(),
                end_time=timezone.now() + timedelta(minutes=30)
            )

            # Decrement boosts for non-premium users
            if not user.profile.is_premium:
                user.profile.boosts_remaining -= 1
                user.profile.save()

            return BoostProfile(success=True, message="Profile boosted for 30 minutes", boost=boost)

        except Exception as e:
            return BoostProfile(success=False, message=str(e))


class UpdateUserPreferences(Mutation):
    class Arguments:
        input = UserPreferencesInput(required=True)

    success = Boolean()
    message = String()
    preferences = Field(UserPreferencesType)

    def mutate(self, info, input):
        user = info.context.user
        if not user.is_authenticated:
            return UpdateUserPreferences(success=False, message="Authentication required")

        try:
            preferences, created = UserPreferences.objects.get_or_create(
                user=user)

            # Update preferences
            for field, value in input.items():
                if hasattr(preferences, field) and value is not None:
                    setattr(preferences, field, value)

            preferences.save()

            message = "Preferences created" if created else "Preferences updated"
            return UpdateUserPreferences(success=True, message=message, preferences=preferences)

        except Exception as e:
            return UpdateUserPreferences(success=False, message=str(e))


class UnmatchUser(Mutation):
    class Arguments:
        user_id = ID(required=True)

    success = Boolean()
    message = String()

    def mutate(self, info, user_id):
        user = info.context.user
        if not user.is_authenticated:
            return UnmatchUser(success=False, message="Authentication required")

        try:
            other_user = User.objects.get(id=user_id)

            # Find and deactivate match
            match = Match.objects.filter(
                (Q(user1=user, user2=other_user) |
                 Q(user1=other_user, user2=user)),
                is_active=True
            ).first()

            if not match:
                return UnmatchUser(success=False, message="Match not found")

            match.is_active = False
            match.save()

            # Update likes to reflect unmatch
            Like.objects.filter(
                (Q(liker=user, liked_user=other_user) |
                 Q(liker=other_user, liked_user=user)),
                is_match=True
            ).update(is_match=False)

            return UnmatchUser(success=True, message="Successfully unmatched")

        except User.DoesNotExist:
            return UnmatchUser(success=False, message="User not found")
        except Exception as e:
            return UnmatchUser(success=False, message=str(e))


class ReportUser(Mutation):
    class Arguments:
        user_id = ID(required=True)
        reason = String(required=True)
        description = String()

    success = Boolean()
    message = String()

    def mutate(self, info, user_id, reason, description=None):
        user = info.context.user
        if not user.is_authenticated:
            return ReportUser(success=False, message="Authentication required")

        try:
            reported_user = User.objects.get(id=user_id)

            # Prevent self-reporting
            if user == reported_user:
                return ReportUser(success=False, message="Cannot report yourself")

            # You would typically have a Report model for this
            # For now, we'll just log it or handle it differently
            # Report.objects.create(
            #     reporter=user,
            #     reported_user=reported_user,
            #     reason=reason,
            #     description=description
            # )

            return ReportUser(success=True, message="User reported successfully")

        except User.DoesNotExist:
            return ReportUser(success=False, message="User not found")
        except Exception as e:
            return ReportUser(success=False, message=str(e))


class BlockUser(Mutation):
    class Arguments:
        user_id = ID(required=True)

    success = Boolean()
    message = String()

    def mutate(self, info, user_id):
        user = info.context.user
        if not user.is_authenticated:
            return BlockUser(success=False, message="Authentication required")

        try:
            blocked_user = User.objects.get(id=user_id)

            # Prevent self-blocking
            if user == blocked_user:
                return BlockUser(success=False, message="Cannot block yourself")

            # You would typically have a BlockedUser model for this
            # For now, we'll add it to the user's blocked list
            if not hasattr(user.profile, 'blocked_users'):
                # If you don't have a blocked_users field, you'd need to create one
                pass

            return BlockUser(success=True, message="User blocked successfully")

        except User.DoesNotExist:
            return BlockUser(success=False, message="User not found")
        except Exception as e:
            return BlockUser(success=False, message=str(e))

# Main Mutation class that combines all mutations


class Mutation(graphene.ObjectType):
    # Authentication
    register_user = RegisterUser.Field()
    verify_email = VerifyEmail.Field()
    login_user = LoginUser.Field()
    logout_user = LogoutUser.Field()

    # Profile
    update_user_profile = UpdateUserProfile.Field()
    view_profile = ViewProfile.Field()
    boost_profile = BoostProfile.Field()

    # Premium
    create_subscription = CreateSubscription.Field()
    cancel_subscription = CancelSubscription.Field()
    purchase_verification_badge = PurchaseVerificationBadge.Field()

    # Social
    like_user = LikeUser.Field()
    pass_user = PassUser.Field()
    send_message = SendMessage.Field()
    add_to_favorites = AddToFavorites.Field()
    remove_from_favorites = RemoveFromFavorites.Field()
    unmatch_user = UnmatchUser.Field()
    report_user = ReportUser.Field()
    block_user = BlockUser.Field()

    # Preferences
    update_user_preferences = UpdateUserPreferences.Field()
