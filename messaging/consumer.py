import json
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.contrib.auth.models import User
from django.utils import timezone

from messaging.models import Message
from messaging.serializers import MessageSerializer
from common.utils import CacheManager


class ChatConsumer(AsyncJsonWebsocketConsumer):
    """Real‑time chat between two matched users.

    URL: ws/chat/<recipient_name>/
    Auth: JWT via header or ?token= query handled by JWTAuthMiddleware.
    Protocol:
      - Incoming: { "action": "message", "content": "..." }
        Also accepts { "message": "..." } for backward compatibility.
      - Outgoing events:
        { "type": "message", "data": <MessageSerializer payload> }
        { "type": "history", "data": [<MessageSerializer payload> ...] }
    """

    async def connect(self):
        self.sender = self.scope.get("user")
        self.recipient_name = self.scope["url_route"]["kwargs"].get("recipient_name")
        self.recipient = await self.get_recipient()

        if not getattr(self.sender, "is_authenticated", False) or not self.recipient:
            await self.close()
            return

        participants = sorted([self.sender.id, self.recipient.id])
        self.group_name = f"chat_{participants[0]}_{participants[1]}"

        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

        history = await self.get_recent_history()
        await self.send_json({"type": "history", "data": history})

    async def disconnect(self, close_code):
        try:
            if hasattr(self, "group_name"):
                await self.channel_layer.group_discard(
                    self.group_name, self.channel_name
                )
        except Exception:
            pass

        # Update last active and invalidate cache
        try:
            await self._touch_last_active()
            if getattr(self, "recipient", None) and getattr(self, "sender", None):
                participants = sorted([self.sender.id, self.recipient.id])
                conversation_identifier = ":".join(map(str, participants))
                await database_sync_to_async(CacheManager.invalidate_cache)(
                    "conversation", conversation_identifier
                )
        except Exception:
            pass

    async def receive_json(self, content, **kwargs):
        """Dispatch incoming actions.

        Supported actions:
          - message: { action: 'message', content: '...' }
          - typing:  { action: 'typing', is_typing: true|false }
          - read:    { action: 'read', up_to_id: <int>|null }
        """
        action = (content.get("action") or "").strip().lower()

        if action == "typing":
            is_typing = bool(content.get("is_typing", True))
            await self.channel_layer.group_send(
                self.group_name,
                {
                    "type": "chat.typing",
                    "payload": {"user_id": self.sender.id, "is_typing": is_typing},
                },
            )
            return

        if action == "read":
            up_to_id = content.get("up_to_id")
            try:
                updated, last_read_id = await self.mark_read_up_to(up_to_id)
            except Exception:
                updated, last_read_id = 0, None
            await self.channel_layer.group_send(
                self.group_name,
                {
                    "type": "chat.read",
                    "payload": {
                        "reader_id": self.sender.id,
                        "updated": updated,
                        "last_read_id": last_read_id,
                    },
                },
            )
            return

        # Default: treat as text message
        text = None
        if action == "message":
            text = (content.get("content") or "").strip()
        if not text and "message" in content:
            text = (content.get("message") or "").strip()

        if not text:
            return

        msg_obj = await self.save_message(text)
        serialized = await self.serialize_message(msg_obj)

        # Broadcast to both participants
        await self.channel_layer.group_send(
            self.group_name,
            {"type": "chat.message", "payload": serialized},
        )

    async def chat_message(self, event):
        await self.send_json({"type": "message", "data": event["payload"]})

    async def chat_typing(self, event):
        await self.send_json({"type": "typing", "data": event["payload"]})

    async def chat_read(self, event):
        await self.send_json({"type": "read_receipt", "data": event["payload"]})

    # DB helpers
    @database_sync_to_async
    def get_recipient(self):
        try:
            return User.objects.get(username=self.recipient_name)
        except User.DoesNotExist:
            return None

    @database_sync_to_async
    def get_recent_history(self):
        qs = (
            Message.objects.filter(
                sender__in=[self.sender, self.recipient],
                recipient__in=[self.sender, self.recipient],
            )
            .select_related("sender__profile", "recipient__profile")
            .order_by("-timestamp")[:50]
        )
        data = MessageSerializer(
            qs, many=True, context={"request": self.scope.get("request")}
        ).data
        if not data:
            data = MessageSerializer(qs, many=True).data
        return data

    @database_sync_to_async
    def save_message(self, message_text: str):
        obj = Message.objects.create(
            sender=self.sender, recipient=self.recipient, content=message_text
        )
        participants = sorted([self.sender.id, self.recipient.id])
        conversation_identifier = ":".join(map(str, participants))
        CacheManager.invalidate_cache("conversation", conversation_identifier)
        return obj

    @database_sync_to_async
    def serialize_message(self, obj: Message):
        data = MessageSerializer(obj).data
        # Ensure is_from_me is accurate without DRF request context
        try:
            data["is_from_me"] = obj.sender_id == getattr(self.sender, "id", None)
        except Exception:
            pass
        return data

    @database_sync_to_async
    def _touch_last_active(self):
        try:
            p = self.sender.profile
            p.last_active = timezone.now()
            p.save(update_fields=["last_active"])
        except Exception:
            pass

    @database_sync_to_async
    def mark_read_up_to(self, up_to_id=None):
        qs = Message.objects.filter(
            sender=self.recipient, recipient=self.sender, is_read=False
        )
        if up_to_id:
            try:
                qs = qs.filter(id__lte=int(up_to_id))
            except Exception:
                pass

        ids = list(qs.values_list("id", flat=True))
        if not ids:
            return 0, None

        updated = qs.update(is_read=True, read_at=timezone.now())

        participants = sorted([self.sender.id, self.recipient.id])
        conversation_identifier = ":".join(map(str, participants))
        CacheManager.invalidate_cache("conversation", conversation_identifier)

        last_read_id = max(ids) if ids else None
        return updated, last_read_id
