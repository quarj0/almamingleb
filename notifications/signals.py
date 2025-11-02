from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db.models.signals import post_save
from django.dispatch import receiver

from notifications.models import Notification
from notifications.serializers import NotificationSerializer
from common.utils import CacheManager


@receiver(post_save, sender=Notification)
def broadcast_notification(sender, instance, created, **kwargs):
    if not created:
        return

    channel_layer = get_channel_layer()
    if channel_layer is None:
        return

    group_name = f"user_notifications_{instance.user_id}"
    CacheManager.invalidate_cache("notifications", instance.user_id)
    payload = NotificationSerializer(instance).data

    async_to_sync(channel_layer.group_send)(
        group_name, {"type": "notification.message", "notification": payload}
    )
