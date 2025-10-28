import logging
from django.shortcuts import get_object_or_404
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from notifications.models import Notification
from common.pagination import StandardResultsSetPagination
from common.utils import CacheManager
from notifications.serializers import NotificationSerializer

logger = logging.getLogger(__name__)


class NotificationViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = NotificationSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user).order_by(
            "-created_at"
        )

    def list(self, request, *args, **kwargs):
        cache_key = CacheManager.get_cache_key("notifications", request.user.id)
        cached_notifications = CacheManager.get_cache(cache_key)
        if cached_notifications:
            return Response(cached_notifications)

        response = super().list(request, *args, **kwargs)
        CacheManager.set_cache(cache_key, response.data, timeout=120)
        return response

    @action(detail=True, methods=["patch"])
    def mark_read(self, request, pk=None):
        try:
            notification = get_object_or_404(Notification, pk=pk, user=request.user)
            notification.is_read = True
            notification.save()
            CacheManager.invalidate_cache("notifications", request.user.id)
            return Response({"success": True, "message": "Notification marked as read"})
        except Exception as exc:
            logger.error("Mark notification read error: %s", exc)
            return Response(
                {"error": "Failed to mark notification as read"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=False, methods=["patch"])
    def mark_all_read(self, request):
        try:
            Notification.objects.filter(user=request.user, is_read=False).update(
                is_read=True
            )
            CacheManager.invalidate_cache("notifications", request.user.id)
            return Response(
                {"success": True, "message": "All notifications marked as read"}
            )
        except Exception as exc:
            logger.error("Mark all notifications read error: %s", exc)
            return Response(
                {"error": "Failed to mark notifications as read"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=False, methods=["delete"])
    def clear_all(self, request):
        try:
            Notification.objects.filter(user=request.user).delete()
            CacheManager.invalidate_cache("notifications", request.user.id)
            return Response({"success": True, "message": "All notifications cleared"})
        except Exception as exc:
            logger.error("Clear notifications error: %s", exc)
            return Response(
                {"error": "Failed to clear notifications"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
