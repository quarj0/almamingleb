from django.db import models
from rest_framework import serializers
from django.contrib.auth import get_user_model
from matchmaking.models import Match
from messaging.models import Message
from profiles.serializers import BasicUserSerializer


User = get_user_model()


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
            "read_at",
            "is_from_me",
        ]
        read_only_fields = ["id", "sender", "timestamp", "is_read", "read_at"]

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
