import logging
from django.contrib.auth.models import User
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from common.utils import CacheManager
from common.premium import PremiumFeatures
from matchmaking.models import Favorite, Like, Match
from common.services import MatchingService, NotificationService, SwipeService
from common.pagination import StandardResultsSetPagination
from matchmaking.serializers import (
    FavoriteCreateSerializer,
    FavoriteSerializer,
    MatchSerializer,
)

logger = logging.getLogger(__name__)


class SwipeAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, action):
        user_id = request.data.get("user_id")
        if not user_id:
            return Response(
                {"error": "user_id is required"}, status=status.HTTP_400_BAD_REQUEST
            )

        try:
            target_user = get_object_or_404(User, pk=user_id)

            if target_user == request.user:
                return Response(
                    {"error": "Cannot swipe on yourself"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            can_swipe, message = SwipeService.can_user_swipe(request.user)
            if not can_swipe:
                return Response(
                    {"error": message, "upgrade_required": True},
                    status=status.HTTP_429_TOO_MANY_REQUESTS,
                )

            if action == "like":
                return self.like_user(request.user, target_user, "regular")
            if action == "super-like":
                return self.like_user(request.user, target_user, "super")
            if action == "pass":
                return self.pass_user(request.user, target_user)

            return Response(
                {"error": "Invalid action"}, status=status.HTTP_400_BAD_REQUEST
            )

        except Exception as exc:
            logger.error("Swipe error: %s", exc)
            return Response(
                {"error": "Swipe action failed"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def like_user(self, user, target_user, like_type):
        if like_type == "super":
            quota = PremiumFeatures.get_super_like_quota(user)
            if quota is not None and user.profile.super_likes_remaining <= 0:
                return Response(
                    {"error": "No super likes remaining", "upgrade_required": True},
                    status=status.HTTP_403_FORBIDDEN,
                )

            if quota is not None:
                user.profile.super_likes_remaining = max(
                    0, user.profile.super_likes_remaining - 1
                )
                user.profile.save(update_fields=["super_likes_remaining"])

        like, is_match = MatchingService.create_like(user, target_user, like_type)

        if not like:
            return Response(
                {"error": "Already liked this user"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        SwipeService.record_swipe(
            user, target_user, "super_like" if like_type == "super" else "like"
        )
        SwipeService.increment_swipe_count(user)
        NotificationService.create_like_notification(user, target_user, like_type)

        CacheManager.invalidate_cache("profile:discover", user.id)
        CacheManager.invalidate_cache("profile:discover", target_user.id)
        CacheManager.invalidate_cache("matches:list", user.id)
        CacheManager.invalidate_cache("matches:list", target_user.id)
        CacheManager.invalidate_cache("matches:conversations", user.id)
        CacheManager.invalidate_cache("matches:conversations", target_user.id)

        response_data = {
            "success": True,
            "is_match": is_match,
            "message": (
                "It's a match! 💕"
                if is_match
                else f"{'Super l' if like_type == 'super' else 'L'}ike sent!"
            ),
        }

        if is_match:
            match = Match.objects.filter(
                Q(user1=user, user2=target_user) | Q(user1=target_user, user2=user),
                is_active=True,
            ).first()
            if match:
                response_data["match"] = MatchSerializer(
                    match, context={"request": self.request}
                ).data

        return Response(response_data)

    def pass_user(self, user, target_user):
        SwipeService.record_swipe(user, target_user, "pass")
        SwipeService.increment_swipe_count(user)
        CacheManager.invalidate_cache("profile:discover", user.id)
        return Response({"success": True, "message": "Passed"})


class MatchViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = MatchSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        return (
            Match.objects.filter(
                Q(user1=self.request.user) | Q(user2=self.request.user), is_active=True
            )
            .select_related("user1__profile", "user2__profile")
            .order_by("-created_at")
        )

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["request"] = self.request
        return context

    def list(self, request, *args, **kwargs):
        cache_key = CacheManager.get_cache_key("matches:list", request.user.id)
        cached_matches = CacheManager.get_cache(cache_key)
        if cached_matches:
            return Response(cached_matches)

        response = super().list(request, *args, **kwargs)
        CacheManager.set_cache(cache_key, response.data, timeout=300)
        return response

    @action(detail=True, methods=["delete"])
    def unmatch(self, request, pk=None):
        try:
            match = self.get_object()
            match.is_active = False
            match.save()

            other_user = match.user2 if match.user1 == request.user else match.user1
            Like.objects.filter(
                Q(liker=request.user, liked_user=other_user)
                | Q(liker=other_user, liked_user=request.user),
                is_match=True,
            ).update(is_match=False)

            CacheManager.invalidate_cache("matches:list", request.user.id)
            CacheManager.invalidate_cache("matches:list", other_user.id)
            CacheManager.invalidate_cache("matches:conversations", request.user.id)
            CacheManager.invalidate_cache("matches:conversations", other_user.id)

            return Response({"success": True, "message": "Successfully unmatched"})

        except Exception as exc:
            logger.error("Unmatch error: %s", exc)
            return Response(
                {"error": "Failed to unmatch"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=False, methods=["get"])
    def conversations(self, request):
        try:
            cache_key = CacheManager.get_cache_key(
                "matches:conversations", request.user.id
            )
            cached_conversations = CacheManager.get_cache(cache_key)
            if cached_conversations:
                return Response(cached_conversations)

            conversations = MatchingService.get_user_conversations(request.user)
            response_data = {"count": len(conversations), "results": conversations}

            CacheManager.set_cache(cache_key, response_data, timeout=300)
            return Response(response_data)
            CacheManager.set_cache(cache_key, conversations, timeout=300)
            return Response({"success": True, "conversations": conversations})
        except Exception as exc:
            logger.error("Conversations error: %s", exc)
            return Response(
                {"error": "Failed to load conversations"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class FavoriteViewSet(viewsets.ModelViewSet):
    serializer_class = FavoriteSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return Favorite.objects.filter(user=self.request.user).select_related(
            "favorite_user__profile"
        )

    def list(self, request, *args, **kwargs):
        if not PremiumFeatures.can_see_likes(request.user):
            return Response(
                {
                    "error": "Upgrade to Premium to see who has saved or liked your profile."
                },
                status=status.HTTP_403_FORBIDDEN,
            )
        return super().list(request, *args, **kwargs)

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["request"] = self.request
        return context

    def list(self, request, *args, **kwargs):
        cache_key = CacheManager.get_cache_key("favorites:list", request.user.id)
        cached_favorites = CacheManager.get_cache(cache_key)
        if cached_favorites:
            return Response(cached_favorites)

        response = super().list(request, *args, **kwargs)
        CacheManager.set_cache(cache_key, response.data, timeout=300)
        return response

    def create(self, request, *args, **kwargs):
        serializer = FavoriteCreateSerializer(
            data=request.data, context={"request": request}
        )
        if serializer.is_valid():
            favorite_user = get_object_or_404(
                User, pk=serializer.validated_data["user_id"]
            )

            favorite, created = Favorite.objects.get_or_create(
                user=request.user, favorite_user=favorite_user
            )

            if not created:
                return Response(
                    {"error": "User already in favorites"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            CacheManager.invalidate_cache("favorites:list", request.user.id)

            return Response(
                {
                    "success": True,
                    "message": "User added to favorites",
                    "favorite": FavoriteSerializer(
                        favorite, context={"request": request}
                    ).data,
                },
                status=status.HTTP_201_CREATED,
            )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def destroy(self, request, *args, **kwargs):
        response = super().destroy(request, *args, **kwargs)
        CacheManager.invalidate_cache("favorites:list", request.user.id)
        return response
