import logging
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from django.utils import timezone
from django.contrib.auth.models import User

from messaging.models import Message, MessageAttachment
from common.services import MatchingService, NotificationService
from common.premium import PremiumFeatures
from common.pagination import StandardResultsSetPagination
from common.utils import CacheManager
from messaging.serializers import MessageSerializer, SendMessageSerializer
from profiles.models import BlockedUser
from profiles.serializers import BasicUserSerializer

logger = logging.getLogger(__name__)


class MessageViewSet(viewsets.ModelViewSet):
    """Handle messaging between matched users"""

    serializer_class = MessageSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = StandardResultsSetPagination

    def get_queryset(self):
        return (
            Message.objects.filter(
                Q(sender=self.request.user) | Q(recipient=self.request.user)
            )
            .select_related("sender__profile", "recipient__profile")
            .order_by("-timestamp")
        )

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["request"] = self.request
        return context

    def create(self, request):
        serializer = SendMessageSerializer(
            data=request.data, context={"request": request}
        )
        if serializer.is_valid():
            try:
                recipient = User.objects.get(
                    id=serializer.validated_data["recipient_id"]
                )
                content = serializer.validated_data.get("content", "")
                files = request.FILES.getlist("attachments")

                if BlockedUser.objects.filter(
                    blocker=request.user, blocked_user=recipient
                ).exists():
                    return Response(
                        {"error": "You have blocked this user."},
                        status=status.HTTP_403_FORBIDDEN,
                    )

                if BlockedUser.objects.filter(
                    blocker=recipient, blocked_user=request.user
                ).exists():
                    return Response(
                        {"error": "You can no longer message this user."},
                        status=status.HTTP_403_FORBIDDEN,
                    )

                with transaction.atomic():
                    message = Message.objects.create(
                        sender=request.user, recipient=recipient, content=content
                    )

                    for uploaded in files:
                        MessageAttachment.objects.create(
                            message=message,
                            file=uploaded,
                            name=(uploaded.name or "")[:255],
                            size=getattr(uploaded, "size", 0) or 0,
                            mime_type=getattr(uploaded, "content_type", "") or "",
                        )

                NotificationService.create_message_notification(
                    request.user, recipient, content
                )

                participants = sorted([request.user.id, recipient.id])
                conversation_identifier = ":".join(map(str, participants))
                CacheManager.invalidate_cache("conversation", conversation_identifier)

                response_serializer = MessageSerializer(
                    message, context={"request": request}
                )
                return Response(
                    {
                        "success": True,
                        "message": "Message sent",
                        "data": response_serializer.data,
                    },
                    status=status.HTTP_201_CREATED,
                )

            except Exception as exc:
                logger.error("Message send error: %s", exc)
                return Response(
                    {"error": "Failed to send message"},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=["get"])
    def conversation(self, request):
        other_user_id = request.query_params.get("user_id")
        if not other_user_id:
            return Response(
                {"error": "user_id parameter is required"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            other_user = get_object_or_404(User, pk=other_user_id)

            if not MatchingService.are_matched(request.user, other_user):
                return Response(
                    {"error": "Can only view conversations with matched users"},
                    status=status.HTTP_403_FORBIDDEN,
                )

            participants = sorted([request.user.id, other_user.id])
            conversation_identifier = ":".join(map(str, participants))
            cache_key = CacheManager.get_cache_key(
                "conversation", conversation_identifier
            )

            is_blocked_by_me = BlockedUser.objects.filter(
                blocker=request.user, blocked_user=other_user
            ).exists()
            has_blocked_me = BlockedUser.objects.filter(
                blocker=other_user, blocked_user=request.user
            ).exists()

            other_user_payload = BasicUserSerializer(
                other_user, context={"request": request}
            ).data

            cached_conversation = CacheManager.get_cache(cache_key)
            if cached_conversation:
                cached_conversation["blocked_status"] = {
                    "is_blocked_by_me": is_blocked_by_me,
                    "has_blocked_me": has_blocked_me,
                }
                cached_conversation["other_user"] = other_user_payload
                return Response(cached_conversation)

            messages = (
                Message.objects.filter(
                    Q(sender=request.user, recipient=other_user)
                    | Q(sender=other_user, recipient=request.user)
                )
                .select_related("sender__profile", "recipient__profile")
                .order_by("timestamp")
            )

            Message.objects.filter(
                sender=other_user, recipient=request.user, is_read=False
            ).update(is_read=True, read_at=timezone.now())

            page = self.paginate_queryset(messages)
            if page is not None:
                serializer = MessageSerializer(
                    page, many=True, context={"request": request}
                )
                response = self.get_paginated_response(serializer.data)
                response.data["other_user"] = other_user_payload
                response.data["blocked_status"] = {
                    "is_blocked_by_me": is_blocked_by_me,
                    "has_blocked_me": has_blocked_me,
                }
                return response

            serializer = MessageSerializer(
                messages, many=True, context={"request": request}
            )
            conversation_payload = {
                "success": True,
                "messages": serializer.data,
                "other_user": other_user_payload,
                "blocked_status": {
                    "is_blocked_by_me": is_blocked_by_me,
                    "has_blocked_me": has_blocked_me,
                },
            }
            CacheManager.set_cache(cache_key, conversation_payload, timeout=120)
            return Response(conversation_payload)

        except Exception as exc:
            logger.error("Conversation error: %s", exc)
            return Response(
                {"error": "Failed to load conversation"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    @action(detail=False, methods=["post"])
    def mark_read(self, request):
        other_user_id = request.data.get("user_id")
        if not other_user_id:
            return Response(
                {"error": "user_id is required"}, status=status.HTTP_400_BAD_REQUEST
            )
        try:
            other_user = get_object_or_404(User, pk=other_user_id)
            if not MatchingService.are_matched(request.user, other_user):
                return Response(
                    {"error": "Can only mark reads for matched users"},
                    status=status.HTTP_403_FORBIDDEN,
                )

            updated = Message.objects.filter(
                sender=other_user, recipient=request.user, is_read=False
            ).update(is_read=True, read_at=timezone.now())

            # Notify other user if requester has read receipts feature
            if updated and PremiumFeatures.has_read_receipts(request.user):
                NotificationService.create_read_receipt_notification(
                    request.user, other_user
                )

            participants = sorted([request.user.id, other_user.id])
            conversation_identifier = ":".join(map(str, participants))
            CacheManager.invalidate_cache("conversation", conversation_identifier)

            return Response({"success": True, "updated": updated})
        except Exception as exc:
            logger.error("Mark read error: %s", exc)
            return Response(
                {"error": "Failed to mark messages as read"},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
