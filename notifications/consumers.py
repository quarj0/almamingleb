from channels.generic.websocket import AsyncJsonWebsocketConsumer


class NotificationConsumer(AsyncJsonWebsocketConsumer):
    group_name_template = "user_notifications_{user_id}"

    async def connect(self):
        user = self.scope.get("user")
        if user is None or user.is_anonymous:
            await self.close()
            return

        self.group_name = self.group_name_template.format(user_id=user.id)
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

    async def disconnect(self, code):
        user = self.scope.get("user")
        if not user or not getattr(self, "group_name", None):
            return
        await self.channel_layer.group_discard(self.group_name, self.channel_name)

    async def receive_json(self, content, **kwargs):
        # Currently, incoming client messages are informational-only.
        # Accept ping messages without broadcasting.
        if content == "ping":
            await self.send_json({"type": "pong"})

    async def notification_message(self, event):
        payload = event.get("notification")
        if payload is None:
            return
        await self.send_json({"notification": payload})
