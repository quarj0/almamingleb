from django.db import models
from rest_framework import serializers
from django.contrib.auth import get_user_model
from matchmaking.models import Match
from messaging.models import Message, MessageAttachment
from profiles.serializers import BasicUserSerializer


User = get_user_model()


class MessageAttachmentSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()
    preview = serializers.SerializerMethodField()

    class Meta:
        model = MessageAttachment
        fields = ["id", "name", "size", "mime_type", "url", "preview"]
        read_only_fields = fields

    def get_url(self, obj):
        url = getattr(obj.file, "url", None)
        request = self.context.get("request")
        if not url:
            return None
        if request and url.startswith("/"):
            return request.build_absolute_uri(url)
        return url

    def get_preview(self, obj):
        # For now use the same URL; frontend already handles file type detection.
        return self.get_url(obj)


class MessageSerializer(serializers.ModelSerializer):
    sender = BasicUserSerializer(read_only=True)
    recipient = BasicUserSerializer(read_only=True)
    is_from_me = serializers.SerializerMethodField()
    attachments = MessageAttachmentSerializer(many=True, read_only=True)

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
            "attachments",
        ]
        read_only_fields = ["id", "sender", "timestamp", "is_read", "read_at"]

    def get_is_from_me(self, obj):
        request = self.context.get("request")
        return request and obj.sender == request.user


class SendMessageSerializer(serializers.Serializer):
    recipient_id = serializers.IntegerField()
    content = serializers.CharField(
        max_length=1000, allow_blank=True, required=False, default=""
    )

    def validate(self, attrs):
        request = self.context.get("request")
        files = request.FILES.getlist("attachments") if request else []
        content = attrs.get("content", "")
        trimmed = content.strip()
        if not trimmed and not files:
            raise serializers.ValidationError("Message cannot be empty.")
        attrs["content"] = trimmed
        return attrs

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
