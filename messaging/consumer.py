import json
from cryptography.fernet import Fernet
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from messaging.models import Message
from django.contrib.auth.models import User
from common.utils import CacheManager
from django.utils import timezone


class ChatConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        self.sender = self.scope["user"]
        self.recipient_name = self.scope["url_route"]["kwargs"]["recipient_name"]
        self.recipient = await self.get_recipient()

        if not self.recipient:
            await self.close()
        else:
            await self.accept()

            # Retrieve and send message history between sender and recipient
            message_history = await self.get_message_history()
            await self.send(text_data=json.dumps({"message_history": message_history}))

    async def disconnect(self, close_code):
        # Update last seen/active and invalidate conversation cache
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

    async def receive(self, text_data):
        text_data_json = json.loads(text_data)
        encrypted_message = text_data_json["message"]

        # Decrypt the message
        decrypted_message = await self.decrypt_message(encrypted_message)

        # Save the message to the database
        await self.save_message(decrypted_message)

        # Send the decrypted message to the recipient
        await self.send(text_data=json.dumps({"message": encrypted_message}))

    @database_sync_to_async
    def encrypt_message(self, message):
        key = self._ensure_fernet_key(self.sender)
        fernet = Fernet(key)
        encrypted_message = fernet.encrypt(message.encode()).decode()
        return encrypted_message

    @database_sync_to_async
    def decrypt_message(self, encrypted_message):
        key = self._ensure_fernet_key(self.sender)
        fernet = Fernet(key)
        decrypted_message = fernet.decrypt(encrypted_message.encode()).decode()
        return decrypted_message

    @database_sync_to_async
    def save_message(self, message):
        # Save the message to the database
        Message.objects.create(
            sender=self.sender, recipient=self.recipient, content=message
        )
        participants = sorted([self.sender.id, self.recipient.id])
        conversation_identifier = ":".join(map(str, participants))
        CacheManager.invalidate_cache("conversation", conversation_identifier)

    @database_sync_to_async
    def get_recipient(self):
        # Retrieve the recipient user based on the provided username or identifier
        try:
            return User.objects.get(username=self.recipient_name)
        except User.DoesNotExist:
            return None

    @database_sync_to_async
    def get_message_history(self):
        # Retrieve all message history between sender and recipient from the database
        message_history = Message.objects.filter(
            sender=self.sender, recipient=self.recipient
        ).order_by("-timestamp")

        # Decrypt the messages
        decrypted_history = []
        key = self._ensure_fernet_key(self.sender)
        fernet = Fernet(key)
        for message in message_history:
            decrypted_message = fernet.decrypt(message.content.encode()).decode()
            decrypted_history.append(decrypted_message)

        return decrypted_history

    @database_sync_to_async
    def _touch_last_active(self):
        try:
            p = self.sender.profile
            p.last_active = timezone.now()
            p.save(update_fields=["last_active"])
        except Exception:
            pass

    # Not decorated: used inside other @database_sync_to_async functions
    def _ensure_fernet_key(self, user):
        # Store/retrieve key from user.profile
        profile = getattr(user, "profile", None)
        existing = None
        if profile and profile.fernet_key:
            try:
                existing = profile.fernet_key.encode()
            except Exception:
                existing = None
        if existing:
            return existing
        # Generate new key and persist
        try:
            new_key = Fernet.generate_key()
            if profile:
                profile.fernet_key = new_key.decode()
                profile.save(update_fields=["fernet_key"])
            return new_key
        except Exception:
            # Fallback static key (last resort); not recommended for production
            return Fernet.generate_key()
