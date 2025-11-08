from django.db.models.signals import post_save
from django.dispatch import receiver

from notifications.models import Notification
from notifications.serializers import NotificationSerializer
from common.utils import CacheManager


@receiver(post_save, sender=Notification)
def broadcast_notification(sender, instance, created, **kwargs):
    if not created:
        return
    # Invalidate any cached notification lists on new notification.
    # Supabase Realtime streams DB changes to clients; no Channels broadcast needed.
    CacheManager.invalidate_cache("notifications", instance.user_id)
    _ = NotificationSerializer(instance).data  # keep serializer warm for consistency
