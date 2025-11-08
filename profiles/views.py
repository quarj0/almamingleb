import logging
from django.contrib.auth.models import User
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.response import Response
from rest_framework.views import APIView

from common.premium import PremiumFeatures
from common.services import MatchingService, SwipeService
from common.pagination import StandardResultsSetPagination
from common.utils import CacheManager
from matchmaking.models import Match, UserPreferences
from profiles.models import (
    BlockedUser,
    Photo,
    ProfileVerificationRequest,
    UserLocation,
    UserProfile,
    UserProfileViewers,
)
from profiles.serializers import (
    BasicUserSerializer,
    BlockedUserSerializer,
    DiscoverySerializer,
    ProfileVerificationRequestSerializer,
    UserPreferencesSerializer,
    UserProfileSerializer,
    UserProfileUpdateSerializer,
)

logger = logging.getLogger(__name__)


class UserProfileViewSet(viewsets.ModelViewSet):
    """Complete user profile management"""

    serializer_class = UserProfileSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = StandardResultsSetPagination
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    search_fields = ["user__username", "about_section", "passions"]
    ordering_fields = ["age", "last_active"]
    filterset_fields = ["university", "gender", "age"]

    def get_queryset(self):
        return (
            UserProfile.objects.select_related("user")
            .exclude(user=self.request.user)
            .filter(user__is_active=True)
        )

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["request"] = self.request
        return context

    @action(detail=False, methods=["get", "patch"])
    def me(self, request):
        profile = request.user.profile

        if request.method == "GET":
            cache_key = CacheManager.get_cache_key("profile:me", request.user.id)
            cached_profile = CacheManager.get_cache(cache_key)
            if cached_profile:
                return Response(cached_profile)

            serializer = UserProfileSerializer(profile, context={"request": request})
            CacheManager.set_cache(cache_key, serializer.data, timeout=600)
            return Response(serializer.data)

        serializer = UserProfileUpdateSerializer(
            profile, data=request.data, partial=True, context={"request": request}
        )
        if serializer.is_valid():
            serializer.save()
            CacheManager.invalidate_cache("profile:me", request.user.id)
            CacheManager.invalidate_cache("profile:stats", request.user.id)

            updated_profile = UserProfileSerializer(
                profile, context={"request": request}
            )
            return Response(
                {
                    "success": True,
                    "message": "Profile updated successfully",
                    "profile": updated_profile.data,
                }
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["get"])
    def discover(self, request):
        try:
            can_swipe, message = SwipeService.can_user_swipe(request.user)
            if not can_swipe:
                return Response(
                    {"error": message, "upgrade_required": True},
                    status=status.HTTP_429_TOO_MANY_REQUESTS,
                )

            raw_filters = {
                "program": request.query_params.get("program"),
                "university": request.query_params.get("university"),
                "interests": request.query_params.get("interests"),
                "level": request.query_params.get("level"),
            }
            advanced_filters_provided = any(
                (v is not None and str(v).strip() != "") for v in raw_filters.values()
            )
            if advanced_filters_provided and not PremiumFeatures.has_advanced_filters(
                request.user
            ):
                return Response(
                    {
                        "error": "Advanced filters require a premium subscription.",
                        "upgrade_required": True,
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

            cache_key_base = "profile:discover"
            if advanced_filters_provided:
                parts = [
                    f"p={raw_filters.get('program') or ''}",
                    f"u={raw_filters.get('university') or ''}",
                    f"i={raw_filters.get('interests') or ''}",
                    f"l={raw_filters.get('level') or ''}",
                ]
                cache_key = CacheManager.get_cache_key(
                    cache_key_base + ":" + "|".join(parts), request.user.id
                )
            else:
                cache_key = CacheManager.get_cache_key(cache_key_base, request.user.id)

            cached_matches = CacheManager.get_cache(cache_key)
            if cached_matches:
                return Response(
                    {
                        "success": True,
                        "matches": cached_matches,
                        "swipe_info": {"can_swipe": can_swipe, "message": message},
                    }
                )

            potential_matches = MatchingService.get_potential_matches(
                request.user,
                limit=10,
                filters=raw_filters if advanced_filters_provided else None,
            )

            if not potential_matches:
                return Response(
                    {"message": "No more potential matches available", "matches": []}
                )

            serializer = DiscoverySerializer(
                [user.profile for user in potential_matches],
                many=True,
                context={"request": request},
            )
            CacheManager.set_cache(cache_key, serializer.data, timeout=120)

            return Response(
                {
                    "success": True,
                    "matches": serializer.data,
                    "swipe_info": {"can_swipe": can_swipe, "message": message},
                }
            )

        except Exception as exc:
            logger.error("Discovery error: %s", exc)
            return Response(
                {"error": "Failed to load matches"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=True, methods=["post"])
    def view(self, request, user_id=None):
        try:
            viewed_user = get_object_or_404(User, pk=user_id)

            if viewed_user != request.user:
                UserProfileViewers.objects.get_or_create(
                    viewer=request.user,
                    viewed_user=viewed_user,
                    defaults={"is_incognito": request.user.profile.incognito_mode},
                )
                CacheManager.invalidate_cache("profile:viewers", viewed_user.id)
                CacheManager.invalidate_cache("profile:stats", viewed_user.id)

            profile_data = UserProfileSerializer(
                viewed_user.profile, context={"request": request}
            ).data

            return Response({"success": True, "profile": profile_data})

        except Exception as exc:
            logger.error("Profile view error: %s", exc)
            return Response(
                {"error": "Failed to load profile"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=False, methods=["get"])
    def viewers(self, request):
        if not PremiumFeatures.can_see_likes(request.user):
            return Response(
                {
                    "error": "Upgrade to Premium to see who has viewed and liked your profile."
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        viewers = request.user.viewed_by.select_related("viewer__profile").order_by(
            "-timestamp"
        )

        cache_key = CacheManager.get_cache_key("profile:viewers", request.user.id)
        cached_viewers = CacheManager.get_cache(cache_key)
        if cached_viewers:
            return Response(cached_viewers)

        viewer_users = [view.viewer for view in viewers]

        page = self.paginate_queryset(viewer_users)
        if page is not None:
            serializer = BasicUserSerializer(
                page, many=True, context={"request": request}
            )
            response = self.get_paginated_response(serializer.data)
            CacheManager.set_cache(cache_key, response.data, timeout=300)
            return response

        serializer = BasicUserSerializer(
            viewer_users, many=True, context={"request": request}
        )
        CacheManager.set_cache(cache_key, serializer.data, timeout=300)
        return Response(serializer.data)

    @action(detail=False, methods=["get"])
    def stats(self, request):
        profile = request.user.profile

        cache_key = CacheManager.get_cache_key("profile:stats", request.user.id)
        cached_stats = CacheManager.get_cache(cache_key)
        if cached_stats:
            return Response(cached_stats)

        has_unlimited = PremiumFeatures.has_unlimited_swipes(request.user)
        daily_cap = PremiumFeatures.get_daily_swipe_cap(request.user)
        remaining_swipes = (
            "unlimited"
            if has_unlimited or daily_cap is None
            else max(daily_cap - profile.daily_swipes_count, 0)
        )
        super_like_quota = PremiumFeatures.get_super_like_quota(request.user)
        premium_snapshot = PremiumFeatures.get_effective_feature_map(request.user)

        stats = {
            "profile_views": request.user.viewed_by.count(),
            "likes_received": request.user.received_likes.count(),
            "likes_given": request.user.given_likes.count(),
            "matches": Match.objects.filter(
                Q(user1=request.user) | Q(user2=request.user), is_active=True
            ).count(),
            "messages_sent": request.user.sent_messages.count(),
            "messages_received": request.user.received_messages.count(),
            "is_premium": profile.is_premium,
            "coins": profile.usercoins,
            "swipe_limit": None if has_unlimited else daily_cap,
            "swipes_remaining": remaining_swipes,
            "super_likes_remaining": profile.super_likes_remaining,
            "boosts_remaining": profile.boosts_remaining,
            "super_likes_quota": super_like_quota,
            "premium_features": premium_snapshot,
        }

        CacheManager.set_cache(cache_key, stats, timeout=300)
        return Response(stats)


class UserPreferencesAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        cache_key = CacheManager.get_cache_key("preferences", request.user.id)
        cached_preferences = CacheManager.get_cache(cache_key)
        if cached_preferences:
            return Response(cached_preferences)

        preferences, _ = UserPreferences.objects.get_or_create(user=request.user)
        serializer = UserPreferencesSerializer(preferences)
        CacheManager.set_cache(cache_key, serializer.data, timeout=600)
        return Response(serializer.data)

    def post(self, request):
        preferences, _ = UserPreferences.objects.get_or_create(user=request.user)
        serializer = UserPreferencesSerializer(preferences, data=request.data)
        if serializer.is_valid():
            serializer.save()
            cache_key = CacheManager.get_cache_key("preferences", request.user.id)
            CacheManager.set_cache(cache_key, serializer.data, timeout=600)
            return Response(
                {"success": True, "message": "Preferences updated successfully"}
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ProfileVerificationRequestView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        latest = ProfileVerificationRequest.objects.filter(user=request.user).first()
        if not latest:
            return Response({"status": "not_submitted"})
        serializer = ProfileVerificationRequestSerializer(
            latest, context={"request": request}
        )
        return Response(serializer.data)

    def post(self, request):
        serializer = ProfileVerificationRequestSerializer(
            data=request.data, context={"request": request}
        )
        if serializer.is_valid():
            ProfileVerificationRequest.objects.filter(
                user=request.user, status="pending"
            ).update(status="rejected", notes="Superseded by new submission")

            verification_request = serializer.save()
            CacheManager.invalidate_cache("preferences", request.user.id)
            return Response(
                {
                    "success": True,
                    "message": "Verification submitted successfully.",
                    "request": ProfileVerificationRequestSerializer(
                        verification_request, context={"request": request}
                    ).data,
                },
                status=status.HTTP_201_CREATED,
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ProfileGalleryView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        file = request.FILES.get("gallery") or request.FILES.get("file")
        if not file:
            return Response(
                {"error": "No image uploaded."}, status=status.HTTP_400_BAD_REQUEST
            )

        photo = Photo.objects.create(user=request.user, image=file)
        CacheManager.invalidate_cache("profile:me", request.user.id)
        CacheManager.invalidate_cache("profile:stats", request.user.id)

        absolute_url = (
            request.build_absolute_uri(photo.image.url) if photo.image else None
        )
        return Response(
            {
                "id": photo.id,
                "image": absolute_url,
                "url": absolute_url,
            },
            status=status.HTTP_201_CREATED,
        )


class ProfileGalleryItemView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request, photo_id):
        photo = get_object_or_404(Photo, pk=photo_id, user=request.user)
        photo.delete()
        CacheManager.invalidate_cache("profile:me", request.user.id)
        CacheManager.invalidate_cache("profile:stats", request.user.id)
        return Response(status=status.HTTP_204_NO_CONTENT)


class UserLocationAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        loc = getattr(request.user, "location", None)
        if not loc:
            return Response(
                {"latitude": None, "longitude": None, "city": "", "country": ""}
            )
        return Response(
            {
                "latitude": loc.latitude,
                "longitude": loc.longitude,
                "city": loc.city,
                "country": loc.country,
                "updated_at": loc.updated_at,
            }
        )

    def post(self, request):
        try:
            lat = request.data.get("latitude")
            lon = request.data.get("longitude")
            if lat is None or lon is None:
                return Response(
                    {"error": "latitude and longitude are required"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            try:
                lat_f = float(lat)
                lon_f = float(lon)
            except (TypeError, ValueError):
                return Response(
                    {"error": "Invalid coordinates"}, status=status.HTTP_400_BAD_REQUEST
                )

            city = request.data.get("city") or ""
            country = request.data.get("country") or ""

            loc, _ = UserLocation.objects.get_or_create(user=request.user)
            loc.latitude = lat_f
            loc.longitude = lon_f
            if city is not None:
                loc.city = city
            if country is not None:
                loc.country = country
            loc.save(
                update_fields=["latitude", "longitude", "city", "country", "updated_at"]
            )

            # Invalidate dependent caches
            CacheManager.invalidate_cache("profile:discover", request.user.id)
            CacheManager.invalidate_cache("matches:conversations", request.user.id)

            return Response(
                {
                    "success": True,
                    "location": {
                        "latitude": loc.latitude,
                        "longitude": loc.longitude,
                        "city": loc.city,
                        "country": loc.country,
                    },
                }
            )
        except Exception as exc:
            logger.error("Update location error: %s", exc)
            return Response(
                {"error": "Failed to update location"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class BlockedUserListCreateView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        blocked_qs = (
            BlockedUser.objects.filter(blocker=request.user)
            .select_related("blocked_user__profile")
            .order_by("-created_at")
        )
        serializer = BlockedUserSerializer(
            blocked_qs, many=True, context={"request": request}
        )
        return Response({"count": blocked_qs.count(), "results": serializer.data})

    def post(self, request):
        serializer = BlockedUserSerializer(
            data=request.data, context={"request": request}
        )
        if serializer.is_valid():
            blocked_entry = serializer.save()
            other_user = blocked_entry.blocked_user

            CacheManager.invalidate_cache("profile:me", request.user.id)
            CacheManager.invalidate_cache("matches:conversations", request.user.id)
            CacheManager.invalidate_cache("matches:conversations", other_user.id)

            participants = sorted([request.user.id, other_user.id])
            conversation_identifier = ":".join(map(str, participants))
            CacheManager.invalidate_cache("conversation", conversation_identifier)

            response_data = BlockedUserSerializer(
                blocked_entry, context={"request": request}
            ).data

            return Response(
                {
                    "success": True,
                    "message": f"{other_user.username} has been blocked.",
                    "blocked": response_data,
                },
                status=status.HTTP_201_CREATED,
            )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class BlockedUserDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request, user_id):
        entry = (
            BlockedUser.objects.filter(blocker=request.user, blocked_user_id=user_id)
            .select_related("blocked_user")
            .first()
        )

        if not entry:
            return Response(
                {"error": "User is not blocked."}, status=status.HTTP_404_NOT_FOUND
            )

        other_user = entry.blocked_user
        entry.delete()

        CacheManager.invalidate_cache("profile:me", request.user.id)
        CacheManager.invalidate_cache("matches:conversations", request.user.id)
        CacheManager.invalidate_cache("matches:conversations", other_user.id)

        participants = sorted([request.user.id, other_user.id])
        conversation_identifier = ":".join(map(str, participants))
        CacheManager.invalidate_cache("conversation", conversation_identifier)

        return Response(
            {"success": True, "message": f"{other_user.username} has been unblocked."}
        )
