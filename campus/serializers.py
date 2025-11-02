from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import Event, StudySession, SafetyCheckIn

User = get_user_model()


class UserProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "username", "email", "first_name", "last_name"]


class EventSerializer(serializers.ModelSerializer):
    attendees = UserProfileSerializer(many=True, read_only=True)
    is_attending = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = [
            "id",
            "title",
            "description",
            "category",
            "location",
            "start_time",
            "tags",
            "capacity",
            "attendees",
            "is_attending",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_at", "updated_at"]

    def get_is_attending(self, obj):
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            return obj.attendees.filter(id=request.user.id).exists()
        return False


class StudySessionSerializer(serializers.ModelSerializer):
    host = UserProfileSerializer(read_only=True)
    attendees = UserProfileSerializer(many=True, read_only=True)
    is_attending = serializers.SerializerMethodField()

    class Meta:
        model = StudySession
        fields = [
            "id",
            "course_code",
            "course_title",
            "focus",
            "meeting_type",
            "location",
            "start_time",
            "duration_minutes",
            "max_size",
            "host",
            "attendees",
            "is_attending",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["created_at", "updated_at"]

    def get_is_attending(self, obj):
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            return obj.attendees.filter(id=request.user.id).exists()
        return False

    def create(self, validated_data):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            raise serializers.ValidationError(
                "Must be authenticated to create study sessions"
            )

        validated_data["host"] = request.user
        return super().create(validated_data)


class SafetyCheckInSerializer(serializers.ModelSerializer):
    user = UserProfileSerializer(read_only=True)

    class Meta:
        model = SafetyCheckIn
        fields = [
            "id",
            "user",
            "contact_name",
            "contact_phone",
            "status",
            "scheduled_time",
            "location",
            "notes",
            "checked_in_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["checked_in_at", "created_at", "updated_at"]

    def create(self, validated_data):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            raise serializers.ValidationError(
                "Must be authenticated to create check-ins"
            )

        validated_data["user"] = request.user
        return super().create(validated_data)
