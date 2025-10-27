import re
from django.conf import settings
from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.mail import send_mail
from django.utils import timezone
from datetime import timedelta
import random
import string
from django.db import models

from payment.models import PremiumSubscription, PremiumTier
from .models import (
    EmailVerification,
    Favorite,
    UserProfileViewers,
    UserProfile,
    Message,
    Like,
    Match,
    ProfileBoost,
    UserPreferences,
    university_choices,
    Notification,
)

User = get_user_model()


class PasswordResetSerializer(serializers.Serializer):
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    token = serializers.CharField()
    email = serializers.EmailField()
    new_password = serializers.CharField(write_only=True)
    confirm_password = serializers.CharField(write_only=True)

    def validate(self, data):
        if data["new_password"] != data["confirm_password"]:
            raise serializers.ValidationError("Passwords do not match")
        validate_password(data["new_password"])
        return data


class ChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)
    confirm_password = serializers.CharField(write_only=True)

    def validate(self, data):
        if data["new_password"] != data["confirm_password"]:
            raise serializers.ValidationError("New passwords do not match")
        validate_password(data["new_password"])
        return data

    def validate_old_password(self, value):
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect")
        return value


class AccountDeleteSerializer(serializers.Serializer):
    password = serializers.CharField(write_only=True)
    delete_reason = serializers.CharField(required=False, allow_blank=True)

    def validate_password(self, value):
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Password is incorrect")
        return value


class NotificationSerializer(serializers.ModelSerializer):
    """Serializer for Notification model"""

    class Meta:
        model = Notification
        fields = ["id", "type", "title", "message", "data", "is_read", "created_at"]
        read_only_fields = ["id", "created_at"]


# University email validation patterns
UNIVERSITY_EMAIL_PATTERNS = {
    "University of Cape Coast": r"^[\w\.-]+@stu\.ucc\.edu\.gh$",
    "University of Ghana": r"^[\w\.-]+@ug\.edu\.gh$",
    "Kwame Nkrumah University of Science and Technology": r"^[\w\.-]+@knust\.edu\.gh$",
    "University of Education, Winneba": r"^[\w\.-]+@stu\.uew\.edu\.gh$",
    "University of Mines and Technology": r"^[\w\.-]+@stu\.umat\.edu\.gh$",
    "University of Development Studies": r"^[\w\.-]+@stu\.uds\.edu\.gh$",
    "University of Professional Studies, Accra": r"^[\w\.-]+@stu\.upsa\.edu\.gh$",
    "University of Energy and Natural Resources": r"^[\w\.-]+@stu\.uenr\.edu\.gh$",
    "University of Health and Allied Sciences": r"^[\w\.-]+@stu\.uhas\.edu\.gh$",
    "Ghana Institute of Management and Public Administration": r"^[\w\.-]+@stu\.gimpa\.edu\.gh$",
    "Accra Technical University": r"^[\w\.-]+@stu\.atu\.edu\.gh$",
    "Ashesi University": r"^[\w\.-]+@ashesi\.edu\.gh$",
    "Central University": r"^[\w\.-]+@stu\.central\.edu\.gh$",
    "Kumasi Technical University": r"^[\w\.-]+@stu\.kstu\.edu\.gh$",
}


def generate_otp():
    return "".join(random.choices(string.digits, k=6))


def send_verification_email(email, otp):
    email_subject = "Flirts - Email Verification"
    email_message = f"""
    Welcome to Flirts! 
    
    Your verification code is: {otp}
    
    This code will expire in 5 minutes.
    
    If you didn't request this, please ignore this email.
    """
    send_mail(
        email_subject,
        email_message,
        settings.EMAIL_HOST_USER,
        [email],
        fail_silently=False,
    )


# Authentication Serializers
class UserRegistrationSerializer(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8)
    confirm_password = serializers.CharField(write_only=True)
    university = serializers.ChoiceField(choices=university_choices)
    gender = serializers.ChoiceField(
        choices=[("male", "Male"), ("female", "Female"), ("other", "Other")]
    )
    age = serializers.IntegerField(min_value=18, max_value=35)
    terms_accepted = serializers.BooleanField()

    def validate_username(self, value):
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError("Username already taken.")
        if len(value) < 3:
            raise serializers.ValidationError(
                "Username must be at least 3 characters long."
            )
        if not re.match(r"^[a-zA-Z0-9_]+$", value):
            raise serializers.ValidationError(
                "Username can only contain letters, numbers, and underscores."
            )
        return value

    def validate_email(self, value):
        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError("User with this email already exists.")

        # Validate university email format
        university_code = self.initial_data.get("university")
        if university_code:
            university_name = dict(university_choices).get(university_code)
            if university_name in UNIVERSITY_EMAIL_PATTERNS:
                pattern = UNIVERSITY_EMAIL_PATTERNS[university_name]
                if not re.match(pattern, value):
                    raise serializers.ValidationError(
                        f"Please use a valid {university_name} student email address."
                    )
        return value

    def validate_password(self, value):
        validate_password(value)
        return value

    def validate_terms_accepted(self, value):
        if not value:
            raise serializers.ValidationError(
                "You must accept the terms and conditions."
            )
        return value

    def validate(self, data):
        if data["password"] != data["confirm_password"]:
            raise serializers.ValidationError("Passwords do not match.")
        return data

    def create(self, validated_data):
        validated_data.pop("confirm_password")
        validated_data.pop("terms_accepted")

        university = validated_data.pop("university")
        gender = validated_data.pop("gender")
        age = validated_data.pop("age")

        try:
            user = User.objects.create_user(
                username=validated_data["username"],
                email=validated_data["email"],
                password=validated_data["password"],
                is_active=False,
            )

            # Create user profile
            UserProfile.objects.create(
                user=user,
                email=validated_data["email"],
                university=university,
                gender=gender,
                age=age,
                date_joined=timezone.now(),
            )

            # Create email verification
            otp = generate_otp()
            EmailVerification.objects.create(
                user=user, otp=otp, created_at=timezone.now()
            )

            # Send verification email
            send_verification_email(user.email, otp)

            return user

        except Exception as e:
            raise serializers.ValidationError(f"Registration failed: {str(e)}")


class EmailVerificationSerializer(serializers.Serializer):
    email = serializers.EmailField()
    otp = serializers.CharField(max_length=6, min_length=6)

    def validate_otp(self, value):
        if not re.match(r"^\d{6}$", value):
            raise serializers.ValidationError("Invalid OTP code.")
        return value

    def validate(self, data):
        email = data.get("email")
        otp = data.get("otp")

        try:
            user = User.objects.get(email=email)
            verification = EmailVerification.objects.get(user=user)

            # Check if OTP matches
            if verification.otp != otp:
                raise serializers.ValidationError("Invalid OTP code.")

            # Check if OTP is expired (5 minutes)
            if timezone.now() - verification.created_at > timedelta(minutes=5):
                raise serializers.ValidationError(
                    "OTP has expired. Please request a new one."
                )

            # Check if already verified
            if user.is_active:
                raise serializers.ValidationError("Email is already verified.")

        except User.DoesNotExist:
            raise serializers.ValidationError("User with this email does not exist.")
        except EmailVerification.DoesNotExist:
            raise serializers.ValidationError(
                "No verification code found for this email."
            )

        data["user"] = user
        data["verification"] = verification
        return data

    def verify_email(self):
        user = self.validated_data["user"]
        verification = self.validated_data["verification"]

        user.is_active = True
        user.save()

        verification.is_verified = True
        verification.save()

        return user


class LoginSerializer(serializers.Serializer):
    username_or_email = serializers.CharField()
    password = serializers.CharField(write_only=True)

    def validate(self, data):
        username_or_email = data.get("username_or_email")
        password = data.get("password")

        # Try to find user by username or email
        user = None
        if "@" in username_or_email:
            try:
                user = User.objects.get(email=username_or_email)
            except User.DoesNotExist:
                pass
        else:
            try:
                user = User.objects.get(username=username_or_email)
            except User.DoesNotExist:
                pass

        if not user:
            raise serializers.ValidationError("Invalid credentials.")

        if not user.check_password(password):
            raise serializers.ValidationError("Invalid credentials.")

        if not user.is_active:
            raise serializers.ValidationError(
                "Account is not verified. Please check your email."
            )

        data["user"] = user
        return data


# Profile Serializers
class BasicUserSerializer(serializers.ModelSerializer):
    """Basic user info for displaying in lists/cards"""

    age = serializers.IntegerField(source="profile.age", read_only=True)
    university_display = serializers.CharField(
        source="profile.get_university_display", read_only=True
    )
    profile_picture = serializers.ImageField(
        source="profile.profile_picture", read_only=True
    )
    is_online = serializers.SerializerMethodField()
    distance = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "age",
            "university_display",
            "profile_picture",
            "is_online",
            "distance",
        ]

    def get_is_online(self, obj):
        # Check if user was active in last 5 minutes
        if hasattr(obj.profile, "last_active"):
            return timezone.now() - obj.profile.last_active < timedelta(minutes=5)
        return False

    def get_distance(self, obj):
        # Calculate distance from current user (if location data available)
        request = self.context.get("request")
        if request and hasattr(request.user, "profile"):
            # Implement distance calculation logic here
            pass
        return None


class UserProfileSerializer(serializers.ModelSerializer):
    username = serializers.CharField(source="user.username", read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    university_display = serializers.CharField(
        source="get_university_display", read_only=True
    )
    is_premium = serializers.SerializerMethodField()
    is_verified = serializers.BooleanField(read_only=True)
    match_percentage = serializers.SerializerMethodField()
    mutual_friends = serializers.SerializerMethodField()
    photos = serializers.SerializerMethodField()

    class Meta:
        model = UserProfile
        fields = [
            "id",
            "username",
            "email",
            "age",
            "university",
            "university_display",
            "gender",
            "profile_picture",
            "basic_information",
            "passions",
            "about_section",
            "gallery",
            "is_premium",
            "is_verified",
            "match_percentage",
            "mutual_friends",
            "photos",
            "last_active",
        ]
        read_only_fields = ["id", "username", "email", "is_verified", "last_active"]

    def get_is_premium(self, obj):
        return (
            hasattr(obj.user, "premium_subscription")
            and obj.user.premium_subscription.is_active()
        )

    def get_match_percentage(self, obj):
        request = self.context.get("request")
        if request and request.user != obj.user:
            # Implement compatibility calculation logic
            return random.randint(75, 99)  # Placeholder
        return None

    def get_mutual_friends(self, obj):
        request = self.context.get("request")
        if request and request.user != obj.user:
            # Implement mutual connections logic
            return []
        return None

    def get_photos(self, obj):
        # Return list of all photos (profile_picture + gallery)
        photos = []
        if obj.profile_picture:
            photos.append(obj.profile_picture.url)
        # Add gallery images logic here
        return photos


class UserProfileUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserProfile
        fields = [
            "age",
            "profile_picture",
            "basic_information",
            "passions",
            "about_section",
            "gallery",
        ]

    def validate_age(self, value):
        if value < 18 or value > 35:
            raise serializers.ValidationError("Age must be between 18 and 35.")
        return value


# Social Interaction Serializers
class LikeSerializer(serializers.ModelSerializer):
    liker = BasicUserSerializer(read_only=True)
    liked_user = BasicUserSerializer(read_only=True)

    class Meta:
        model = Like
        fields = ["id", "liker", "liked_user", "like_type", "is_match", "created_at"]


class MatchSerializer(serializers.ModelSerializer):
    other_user = serializers.SerializerMethodField()
    last_message = serializers.SerializerMethodField()
    unread_count = serializers.SerializerMethodField()

    class Meta:
        model = Match
        fields = ["id", "other_user", "created_at", "last_message", "unread_count"]

    def get_other_user(self, obj):
        request = self.context.get("request")
        if request:
            other_user = obj.user2 if obj.user1 == request.user else obj.user1
            return BasicUserSerializer(other_user, context=self.context).data
        return None

    def get_last_message(self, obj):
        last_message = (
            Message.objects.filter(
                sender__in=[obj.user1, obj.user2], recipient__in=[obj.user1, obj.user2]
            )
            .order_by("-timestamp")
            .first()
        )

        if last_message:
            return {
                "content": (
                    last_message.content[:50] + "..."
                    if len(last_message.content) > 50
                    else last_message.content
                ),
                "timestamp": last_message.timestamp,
                "is_from_me": last_message.sender == self.context.get("request").user,
            }
        return None

    def get_unread_count(self, obj):
        request = self.context.get("request")
        if request:
            return Message.objects.filter(
                sender__in=[obj.user1, obj.user2], recipient=request.user, is_read=False
            ).count()
        return 0


class MessageSerializer(serializers.ModelSerializer):
    sender = BasicUserSerializer(read_only=True)
    recipient = BasicUserSerializer(read_only=True)
    is_from_me = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = [
            "id",
            "sender",
            "recipient",
            "content",
            "timestamp",
            "is_read",
            "is_from_me",
        ]
        read_only_fields = ["id", "sender", "timestamp", "is_read"]

    def get_is_from_me(self, obj):
        request = self.context.get("request")
        return request and obj.sender == request.user


class SendMessageSerializer(serializers.Serializer):
    recipient_id = serializers.IntegerField()
    content = serializers.CharField(max_length=1000)

    def validate_content(self, value):
        if not value.strip():
            raise serializers.ValidationError("Message cannot be empty.")
        return value.strip()

    def validate_recipient_id(self, value):
        try:
            recipient = User.objects.get(id=value)
            request = self.context.get("request")

            if request and recipient == request.user:
                raise serializers.ValidationError("Cannot send message to yourself.")

            # Check if users are matched
            if request:
                match_exists = Match.objects.filter(
                    models.Q(user1=request.user, user2=recipient)
                    | models.Q(user1=recipient, user2=request.user),
                    is_active=True,
                ).exists()

                if not match_exists:
                    raise serializers.ValidationError("Can only message matched users.")

        except User.DoesNotExist:
            raise serializers.ValidationError("Recipient not found.")

        return value


# Premium Features Serializers
class PremiumTierSerializer(serializers.ModelSerializer):
    class Meta:
        model = PremiumTier
        fields = "__all__"


class PremiumSubscriptionSerializer(serializers.ModelSerializer):
    tier = PremiumTierSerializer(read_only=True)
    days_remaining = serializers.SerializerMethodField()

    class Meta:
        model = PremiumSubscription
        fields = [
            "id",
            "tier",
            "billing_cycle",
            "status",
            "end_date",
            "auto_renew",
            "days_remaining",
        ]

    def get_days_remaining(self, obj):
        if obj.end_date:
            days = (obj.end_date - timezone.now().date()).days
            return max(0, days)
        return 0


class SubscriptionCreateSerializer(serializers.Serializer):
    tier_id = serializers.IntegerField()
    billing_cycle = serializers.ChoiceField(
        choices=[("monthly", "Monthly"), ("annual", "Annual")]
    )
    payment_method_id = serializers.CharField()

    def validate_tier_id(self, value):
        try:
            PremiumTier.objects.get(id=value)
        except PremiumTier.DoesNotExist:
            raise serializers.ValidationError("Invalid premium tier.")
        return value


# Preferences and Settings Serializers
class UserPreferencesSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserPreferences
        fields = "__all__"
        read_only_fields = ["user"]


class FavoriteSerializer(serializers.ModelSerializer):
    favorite_user = BasicUserSerializer(read_only=True)

    class Meta:
        model = Favorite
        fields = ["id", "favorite_user", "timestamp"]


class FavoriteCreateSerializer(serializers.Serializer):
    user_id = serializers.IntegerField()

    def validate_user_id(self, value):
        try:
            user = User.objects.get(id=value)
            request = self.context.get("request")

            if request and user == request.user:
                raise serializers.ValidationError("Cannot add yourself to favorites.")

            # Check if already in favorites
            if (
                request
                and Favorite.objects.filter(
                    user=request.user, favorite_user=user
                ).exists()
            ):
                raise serializers.ValidationError("User is already in favorites.")

        except User.DoesNotExist:
            raise serializers.ValidationError("User not found.")

        return value


class ProfileViewersSerializer(serializers.ModelSerializer):
    viewer = BasicUserSerializer(read_only=True)

    class Meta:
        model = UserProfileViewers
        fields = ["id", "viewer", "timestamp", "is_incognito"]


class ProfileBoostSerializer(serializers.ModelSerializer):
    time_remaining = serializers.SerializerMethodField()

    class Meta:
        model = ProfileBoost
        fields = ["id", "start_time", "end_time", "time_remaining"]

    def get_time_remaining(self, obj):
        if obj.end_time > timezone.now():
            remaining = obj.end_time - timezone.now()
            return int(remaining.total_seconds() / 60)  # Minutes remaining
        return 0


# Utility Serializers
class DiscoverySerializer(serializers.ModelSerializer):
    """Serializer for the discovery/swipe feed"""

    user_info = BasicUserSerializer(source="user", read_only=True)
    photos = serializers.SerializerMethodField()
    interests = serializers.SerializerMethodField()
    is_super_like_available = serializers.SerializerMethodField()

    class Meta:
        model = UserProfile
        fields = [
            "id",
            "user_info",
            "age",
            "about_section",
            "photos",
            "interests",
            "is_super_like_available",
        ]

    def get_photos(self, obj):
        photos = []
        if obj.profile_picture:
            photos.append(obj.profile_picture.url)
        # Add gallery photos logic
        return photos

    def get_interests(self, obj):
        if obj.passions:
            return obj.passions.split(",")
        return []

    def get_is_super_like_available(self, obj):
        request = self.context.get("request")
        if request and hasattr(request.user, "profile"):
            return (
                request.user.profile.super_likes_remaining > 0
                or request.user.profile.is_premium
            )
        return False
