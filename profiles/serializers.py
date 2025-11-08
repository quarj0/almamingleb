from curses.ascii import US
import random
import json
from math import radians, sin, cos, sqrt, atan2
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import serializers

from matchmaking.models import UserPreferences
from profiles.models import (
    BlockedUser,
    Photo,
    ProfileBoost,
    ProfileVerificationRequest,
    UserProfile,
    UserProfileViewers,
)

User = get_user_model()


class BasicUserSerializer(serializers.ModelSerializer):
    university_display = serializers.CharField(
        source="profile.get_university_display", read_only=True
    )
    profile_picture = serializers.ImageField(
        source="profile.profile_picture", read_only=True
    )
    is_online = serializers.SerializerMethodField()
    distance = serializers.SerializerMethodField()
    major = serializers.SerializerMethodField()
    last_active = serializers.DateTimeField(
        source="profile.last_active", read_only=True
    )

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "major",
            "university_display",
            "profile_picture",
            "is_online",
            "distance",
            "last_active",
        ]

    def get_is_online(self, obj):
        if hasattr(obj.profile, "last_active"):
            return timezone.now() - obj.profile.last_active < timedelta(minutes=5)
        return False

    def get_distance(self, obj):
        """Haversine distance (km) between request.user and obj."""
        request = self.context.get("request")
        if not request:
            return None
        me = getattr(request.user, "location", None)
        other = getattr(obj, "location", None)
        if not me or not other:
            return None
        try:
            lat1, lon1 = float(me.latitude), float(me.longitude)
            lat2, lon2 = float(other.latitude), float(other.longitude)
        except (TypeError, ValueError):
            return None

        R = 6371.0
        dlat = radians(lat2 - lat1)
        dlon = radians(lon2 - lon1)
        a = (
            sin(dlat / 2) ** 2
            + cos(radians(lat1)) * cos(radians(lat2)) * sin(dlon / 2) ** 2
        )
        c = 2 * atan2(sqrt(a), sqrt(1 - a))
        return round(R * c, 1)

    def get_major(self, obj):
        bi = getattr(obj.profile, "basic_information", None)
        if not bi:
            return None
        data = None
        if isinstance(bi, dict):
            data = bi
        elif isinstance(bi, str):
            try:
                parsed = json.loads(bi)
                if isinstance(parsed, dict):
                    data = parsed
            except Exception:
                data = None
        if not isinstance(data, dict):
            return None
        return (
            data.get("Program")
            or data.get("program")
            or data.get("major")
            or data.get("Major")
        )


class BlockedUserSerializer(serializers.ModelSerializer):
    blocked_user = BasicUserSerializer(read_only=True)
    blocked_user_id = serializers.IntegerField(write_only=True)

    class Meta:
        model = BlockedUser
        fields = ["id", "blocked_user", "blocked_user_id", "created_at"]
        read_only_fields = ["id", "blocked_user", "created_at"]

    def validate_blocked_user_id(self, value):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            raise serializers.ValidationError("Authentication required.")

        if request.user.id == value:
            raise serializers.ValidationError("You cannot block yourself.")

        if not User.objects.filter(pk=value, is_active=True).exists():
            raise serializers.ValidationError("User not found.")

        return value

    def create(self, validated_data):
        request = self.context["request"]
        blocked_user = User.objects.get(pk=validated_data["blocked_user_id"])
        blocked_entry, _ = BlockedUser.objects.get_or_create(
            blocker=request.user, blocked_user=blocked_user
        )
        return blocked_entry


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
    gallery_photos = serializers.SerializerMethodField()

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
            "gallery_photos",
            "last_active",
        ]
        read_only_fields = ["id", "username", "email", "is_verified", "last_active"]

    def get_is_premium(self, obj):
        return (
            hasattr(obj.user, "premium_subscription")
            and obj.user.premium_subscription.is_active
        )

    def get_match_percentage(self, obj):
        request = self.context.get("request")
        if request and request.user != obj.user:
            return random.randint(75, 99)
        return None

    def get_mutual_friends(self, obj):
        request = self.context.get("request")
        if request and request.user != obj.user:
            return []
        return None

    def get_photos(self, obj):
        request = self.context.get("request")
        photos = []
        if obj.profile_picture:
            try:
                url = obj.profile_picture.url
                if request:
                    url = request.build_absolute_uri(url)
                photos.append(url)
            except Exception:
                pass
        return photos

    def get_gallery_photos(self, obj):
        request = self.context.get("request")
        photos = []

        try:
            for photo in obj.user.photos.select_related("user").all():
                if not photo.image:
                    continue

                try:
                    image_url = photo.image.url
                    if request is not None:
                        image_url = request.build_absolute_uri(image_url)

                    photos.append(
                        {
                            "id": photo.id,
                            "url": image_url,
                            "is_profile_picture": photo.is_profile_picture,
                            "order": photo.order,
                        }
                    )
                except Exception:
                    continue

        except Exception:
            pass

        return sorted(photos, key=lambda x: (x["order"], x["id"]))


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

    def update(self, instance, validated_data):
        if "profile_picture" in validated_data:
            # If there was a previous profile photo in Photos model, unset it
            Photo.objects.filter(user=instance.user, is_profile_picture=True).update(
                is_profile_picture=False
            )

            # Create a new photo entry if a profile picture is uploaded
            try:
                if validated_data["profile_picture"]:
                    photo = Photo.objects.create(
                        user=instance.user,
                        image=validated_data["profile_picture"],
                        is_profile_picture=True,
                        order=0,
                    )
            except Exception as e:
                pass  # Handle gracefully if photo creation fails

        return super().update(instance, validated_data)

    def validate_age(self, value):
        if value < 18 or value > 35:
            raise serializers.ValidationError("Age must be between 18 and 35.")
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
            return int(remaining.total_seconds() / 60)
        return 0


class DiscoverySerializer(serializers.ModelSerializer):
    user_info = BasicUserSerializer(source="user", read_only=True)
    photos = serializers.SerializerMethodField()
    interests = serializers.SerializerMethodField()
    is_super_like_available = serializers.SerializerMethodField()
    major = serializers.SerializerMethodField()

    class Meta:
        model = UserProfile
        fields = [
            "id",
            "user_info",
            "major",
            "about_section",
            "photos",
            "interests",
            "is_super_like_available",
        ]

    def get_photos(self, obj):
        photos = []
        if obj.profile_picture:
            photos.append(obj.profile_picture.url)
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

    def get_major(self, obj):
        bi = getattr(obj, "basic_information", None)
        if not bi:
            return None
        data = None
        if isinstance(bi, dict):
            data = bi
        elif isinstance(bi, str):
            try:
                parsed = json.loads(bi)
                if isinstance(parsed, dict):
                    data = parsed
            except Exception:
                data = None
        if not isinstance(data, dict):
            return None
        return (
            data.get("Program")
            or data.get("program")
            or data.get("major")
            or data.get("Major")
        )


class UserPreferencesSerializer(serializers.ModelSerializer):
    class Meta:
        model = UserPreferences
        fields = "__all__"
        read_only_fields = ["user"]


class ProfileVerificationRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProfileVerificationRequest
        fields = [
            "id",
            "university_email",
            "student_id",
            "attachment",
            "status",
            "notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "status", "notes", "created_at", "updated_at"]

    def create(self, validated_data):
        request = self.context.get("request")
        user = getattr(request, "user", None)
        return ProfileVerificationRequest.objects.create(user=user, **validated_data)
