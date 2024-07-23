import re
from django.conf import settings
from rest_framework import serializers
from django.contrib.auth import get_user_model
from django.contrib.auth.models import User
from .models import EmailVerification, Favorite, UserProfileViewers, UserProfile, Message
from rest_framework.authtoken.models import Token
from django.contrib.auth.password_validation import validate_password
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from django.utils.translation import gettext_lazy as _
from django.core.exceptions import ObjectDoesNotExist
from django.core.validators import validate_email
from django.core.mail import send_mail
from django.utils import timezone
import random
import string
from django.contrib.auth.tokens import default_token_generator

User = get_user_model()

UNIVERSITY_EMAIL_PATTERNS = {
    'University of Cape Coast': r'^[\w\.-]+@stu\.ucc\.edu\.gh$',
    'Kwame Nkrumah University of Science and Technology': r'^[\w\.-]+@knust\.edu\.gh$',
    'University of Education, Winneba': r'^[\w\.-]+@stu\.\uew\.edu\.gh$',
    'University of Mines and Technology': r'^[\w\.-]+@stu\.umat\.edu\.gh$',
    'University of Development Studies': r'^[\w\.-]+@stu\.uds\.edu\.gh$',
    'University of Professional Studies': r'^[\w\.-]+@stu\.upsa\.edu\.gh$',
    'University of Energy and Natural Resources': r'^[\w\.-]+@stu\.uenr\.edu\.gh$',
    'University of Health and Allied Sciences': r'^[\w\.-]+@stu\.uhas\.edu\.gh$',
    'Ghana Institute of Management and Public Administration': r'^[\w\.-]+@stu\.gimpa\.edu\.gh$',
    'Accra Technical University': r'^[\w\.-]+@stu\.atu\.edu\.gh$',
    'Ashesi University': r'^[\w\.-]+@stu\.ashesi\.ashesi\.gh$',
    'Central University': r'^[\w\.-]+@stu\.central\.edu\.gh$',
    'Kumasi Technical University': r'^[\w\.-]+@stu\.kstu\.edu\.gh$',
}


def generate_otp():
    return ''.join(random.choices(string.digits, k=6))

def send_verification_email(email, otp):
    email_subject = 'Your OTP Code'
    email_message = f'Your OTP code is {otp}. It will expire in 5 minutes.'
    send_mail(email_subject, email_message, settings.EMAIL_HOST_USER, [email], fail_silently=False)

class UserRegistrationSerializer(serializers.ModelSerializer):
    university = serializers.CharField(write_only=True)
    gender = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ("id", "username", "email", "password", "university", "gender")
        extra_kwargs = {"password": {"write_only": True}}

    def validate_email(self, value):
        university = self.initial_data.get('university')

        if university in UNIVERSITY_EMAIL_PATTERNS:
            pattern = UNIVERSITY_EMAIL_PATTERNS[university]
            if not re.match(pattern, value):
                raise serializers.ValidationError(f"Invalid email address for {university}. Please use a valid student email.")

        if User.objects.filter(email=value).exists():
            raise serializers.ValidationError('A user with this email already exists!')
        return value

    def create(self, validated_data):
        university = validated_data.pop('university')
        gender = validated_data.pop('gender')

        try:
            user = User.objects.create_user(
                username=validated_data['username'],
                email=validated_data['email'],
                password=validated_data['password'],
                is_active=False
            )
            UserProfile.objects.create(
                user=user,
                university=university,
                gender=gender,
            )
            otp = generate_otp()
            EmailVerification.objects.create(user=user, otp=otp)
            send_verification_email(user.email, otp)
        except Exception as e:
            raise serializers.ValidationError(f"Failed to create user: {str(e)}")

        return user

class EmailVerificationSerializer(serializers.Serializer):
    otp = serializers.CharField(max_length=6)
    email = serializers.EmailField()

    def validate_otp(self, value):
        if not re.match(r'^\d{6}$', value):
            raise serializers.ValidationError("OTP must be a 6-digit number.")
        return value

    def validate(self, data):
        otp = data.get('otp')
        email = data.get('email')
        user = User.objects.filter(email=email).first()
        if not user:
            raise serializers.ValidationError("User with this email does not exist.")

        email_verification = EmailVerification.objects.filter(user=user).first()
        if not email_verification:
            raise serializers.ValidationError("Email verification does not exist.")

        if email_verification.otp != otp:
            raise serializers.ValidationError("Invalid OTP.")

        return data

    def verify_email(self):
        email = self.validated_data['email']
        user = User.objects.get(email=email)
        user.is_active = True
        user.emailverification.is_verified = True
        user.save()
        user.emailverification.save()

class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserProfile
        fields = (
            "id", "username", "email", "password", "university", "gender",
            "profile_picture", "basic_information", "passions", "about_section", "gallery",
        )
        extra_kwargs = {"password": {"write_only": True}}

    def create(self, validated_data):
        user = User.objects.create_user(
            username=validated_data['username'],
            email=validated_data['email'],
            password=validated_data['password'],
        )
        UserProfile.objects.create(
            user=user,
            university=validated_data.get('university'),
            gender=validated_data.get('gender'),
            profile_picture=validated_data.get('profile_picture'),
            basic_information=validated_data.get('basic_information'),
            passions=validated_data.get('passions'),
            about_section=validated_data.get('about_section'),
            gallery=validated_data.get('gallery'),
        )
        return user.profile

    def update(self, instance, validated_data):
        user = instance.user
        instance.university = validated_data.get('university', instance.university)
        instance.gender = validated_data.get('gender', instance.gender)
        instance.profile_picture = validated_data.get('profile_picture', instance.profile_picture)
        instance.basic_information = validated_data.get('basic_information', instance.basic_information)
        instance.passions = validated_data.get('passions', instance.passions)
        instance.about_section = validated_data.get('about_section', instance.about_section)
        instance.gallery = validated_data.get('gallery', instance.gallery)

        user.username = validated_data.get('username', user.username)
        user.email = validated_data.get('email', user.email)
        if 'password' in validated_data:
            user.set_password(validated_data['password'])
        user.save()
        instance.save()
        return instance

class CustomPasswordResetSerializer(serializers.Serializer):
    email = serializers.EmailField()

    def validate_email(self, email):
        validate_email(email)
        try:
            User.objects.get(email=email)
        except ObjectDoesNotExist:
            raise serializers.ValidationError("User with this email does not exist.")
        return email

    def send_reset_email(self):
        user = User.objects.get(email=self.validated_data["email"])
        uid = urlsafe_base64_encode(force_bytes(user.pk))
        token = default_token_generator.make_token(user)
        return uid, token

class CustomChangePasswordSerializer(serializers.Serializer):
    old_password = serializers.CharField(required=True)
    new_password = serializers.CharField(required=True)

    def validate_old_password(self, value):
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Invalid old password.")
        return value

    def validate_new_password(self, value):
        validate_password(value)
        return value

    def change_password(self):
        user = self.context["request"].user
        user.set_password(self.validated_data["new_password"])
        user.save()

class FavoriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Favorite
        fields = ("id", "user", "favorite_user", "timestamp")

class ProfileViewSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserProfileViewers
        fields = ("id", "viewer", "viewed_user", "timestamp")

class UserSerializer(serializers.ModelSerializer):
    auth_token = serializers.SerializerMethodField()

    class Meta:
        model = UserProfile
        fields = ("id", "username", "email", "auth_token")
        read_only_fields = ("id", "username", "email")

    def get_auth_token(self, obj):
        token, created = Token.objects.get_or_create(user=obj.user)
        return token.key

class MessageSerializer(serializers.ModelSerializer):
    sender = UserSerializer()
    recipient = UserSerializer()

    class Meta:
        model = Message
        fields = '__all__'
