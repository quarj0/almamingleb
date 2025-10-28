import random
import re
import string
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.mail import send_mail
from django.utils import timezone
from rest_framework import serializers

from authentication.models import EmailVerification
from profiles.models import UserProfile, university_choices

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


UNIVERSITY_EMAIL_PATTERNS = {
    "University of Cape Coast": r"^[\w\.-]+@stu\.ucc\.edu\.gh$",
    "University of Ghana": r"^[\w\.-]+@ug\.edu\.gh$",
    "Kwame Nkrumah University of Science and Technology": r"^[\w\.-]+@st\.knust\.edu\.gh$",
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


def generate_otp() -> str:
    return "".join(random.choices(string.digits, k=6))


def send_verification_email(email: str, otp: str) -> None:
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

            UserProfile.objects.create(
                user=user,
                email=validated_data["email"],
                university=university,
                gender=gender,
                age=age,
                date_joined=timezone.now(),
            )

            otp = generate_otp()
            EmailVerification.objects.create(
                user=user, otp=otp, created_at=timezone.now()
            )

            send_verification_email(user.email, otp)

            return user

        except Exception as exc:
            raise serializers.ValidationError(f"Registration failed: {str(exc)}")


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

            if verification.otp != otp:
                raise serializers.ValidationError("Invalid OTP code.")

            if timezone.now() - verification.created_at > timedelta(minutes=5):
                raise serializers.ValidationError(
                    "OTP has expired. Please request a new one."
                )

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
