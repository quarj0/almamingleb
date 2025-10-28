from django.contrib.auth import get_user_model
from django.db import models
from rest_framework import serializers

from matchmaking.models import Favorite, Like, Match
from messaging.models import Message
from profiles.serializers import BasicUserSerializer

User = get_user_model()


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
            content = (
                last_message.content[:50] + "..."
                if len(last_message.content) > 50
                else last_message.content
            )
            return {
                "content": content,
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
