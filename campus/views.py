from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.utils import timezone
from .models import Event, StudySession, SafetyCheckIn
from .serializers import (
    EventSerializer,
    StudySessionSerializer,
    SafetyCheckInSerializer,
)


class EventViewSet(viewsets.ModelViewSet):
    queryset = Event.objects.all()
    serializer_class = EventSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = Event.objects.all()
        category = self.request.query_params.get("category", None)
        if category:
            queryset = queryset.filter(category=category)
        return queryset.filter(start_time__gte=timezone.now()).order_by("start_time")

    @action(detail=True, methods=["post"])
    def rsvp(self, request, pk=None):
        event = self.get_object()
        user = request.user

        if event.attendees.filter(id=user.id).exists():
            event.attendees.remove(user)
            attending = False
        else:
            if event.attendees.count() >= event.capacity:
                return Response(
                    {"error": "Event is at capacity"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            event.attendees.add(user)
            attending = True

        serializer = self.get_serializer(event)
        data = serializer.data
        data["attending"] = attending
        return Response(data)


class StudySessionViewSet(viewsets.ModelViewSet):
    queryset = StudySession.objects.all()
    serializer_class = StudySessionSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = StudySession.objects.all()
        course_code = self.request.query_params.get("course_code", None)
        if course_code:
            queryset = queryset.filter(course_code=course_code)
        return queryset.filter(start_time__gte=timezone.now()).order_by("start_time")

    @action(detail=True, methods=["post"])
    def toggle_attendance(self, request, pk=None):
        session = self.get_object()
        user = request.user

        if session.attendees.filter(id=user.id).exists():
            session.attendees.remove(user)
            attending = False
        else:
            if session.attendees.count() >= session.max_size:
                return Response(
                    {"error": "Study session is at capacity"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            session.attendees.add(user)
            attending = True

        serializer = self.get_serializer(session)
        data = serializer.data
        data["attending"] = attending
        return Response(data)


class SafetyCheckInViewSet(viewsets.ModelViewSet):
    serializer_class = SafetyCheckInSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return SafetyCheckIn.objects.filter(user=self.request.user)

    @action(detail=True, methods=["post"])
    def check_in(self, request, pk=None):
        check_in = self.get_object()

        if check_in.user != request.user:
            return Response(
                {"error": "Cannot check in for another user"},
                status=status.HTTP_403_FORBIDDEN,
            )

        if check_in.status != "scheduled":
            return Response(
                {"error": f"Check-in is already {check_in.status}"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        check_in.check_in()
        serializer = self.get_serializer(check_in)
        return Response(serializer.data)
