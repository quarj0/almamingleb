from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.db.models import Q, F
from django.utils import timezone
from datetime import timedelta

from common.premium_mixins import AdvancedFiltersMixin
from .models import AdvancedFilter, FilterMatch
from .serializers import AdvancedFilterSerializer, FilterMatchSerializer
from profiles.models import UserProfile


class AdvancedFilterViewSet(AdvancedFiltersMixin, viewsets.ModelViewSet):
    """
    ViewSet for managing advanced filters and retrieving matches.
    Requires premium subscription to use advanced filters.
    """

    serializer_class = AdvancedFilterSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return AdvancedFilter.objects.filter(user=self.request.user)

    @action(detail=True, methods=["post"])
    def apply(self, request, pk=None):
        """Apply the filter and get matching profiles"""
        filter_obj = self.get_object()

        # Build filter query
        matches_query = UserProfile.objects.select_related("user").all()
        matched_criteria = []

        # Basic filtering
        matches_query = matches_query.filter(
            user__is_active=True, show_me_on_app=True
        ).exclude(user=request.user)

        # Faculty filter
        if filter_obj.faculty:
            matches_query = matches_query.filter(faculty=filter_obj.faculty)
            matched_criteria.append("faculty")

        # Year group filter
        if filter_obj.year_group:
            matches_query = matches_query.filter(year_group=filter_obj.year_group)
            matched_criteria.append("year_group")

        # Activity filter
        if filter_obj.last_active_days:
            active_since = timezone.now() - timedelta(days=filter_obj.last_active_days)
            matches_query = matches_query.filter(user__last_login__gte=active_since)
            matched_criteria.append("recently_active")

        # Verification filter
        if filter_obj.verified_only:
            matches_query = matches_query.filter(is_verified=True)
            matched_criteria.append("verified")

        # Process matches and calculate scores
        results = []
        for profile in matches_query:
            score = 0
            criteria = matched_criteria.copy()

            # Calculate match score
            if (
                filter_obj.same_faculty
                and profile.faculty == request.user.profile.faculty
            ):
                score += 25
                criteria.append("same_faculty")

            if (
                filter_obj.same_year
                and profile.year_group == request.user.profile.year_group
            ):
                score += 25
                criteria.append("same_year")

            # Interest matching
            if filter_obj.interests:
                user_interests = set(profile.interests or [])
                filter_interests = set(filter_obj.interests)
                common_interests = user_interests.intersection(filter_interests)

                if len(common_interests) >= filter_obj.min_common_interests:
                    score += min(50, len(common_interests) * 10)
                    criteria.append("interests")

            # Create or update match record if score meets minimum threshold
            if score >= 25:  # Minimum 25% match required
                match, created = FilterMatch.objects.update_or_create(
                    filter=filter_obj,
                    user=request.user,
                    matched_user=profile.user,
                    defaults={"score": score, "matched_criteria": criteria},
                )
                results.append(match)

        # Sort by score and return
        results.sort(key=lambda x: x.score, reverse=True)
        serializer = FilterMatchSerializer(results, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=["get"])
    def matches(self, request, pk=None):
        """Get existing matches for this filter"""
        filter_obj = self.get_object()
        matches = FilterMatch.objects.filter(
            filter=filter_obj, user=request.user
        ).select_related("matched_user")

        serializer = FilterMatchSerializer(matches, many=True)
        return Response(serializer.data)
