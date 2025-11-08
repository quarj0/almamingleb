from django.db import models

from django.utils.timezone import now

from django.conf import settings


class Event(models.Model):
    title = models.CharField(max_length=200)
    description = models.TextField()
    category = models.CharField(max_length=50)
    location = models.CharField(max_length=200)
    start_time = models.DateTimeField()
    tags = models.JSONField(default=list)
    capacity = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    attendees = models.ManyToManyField(
        settings.AUTH_USER_MODEL, related_name="attending_events", blank=True
    )

    class Meta:
        ordering = ["-start_time"]

    def __str__(self):
        return f"{self.title} @ {self.location} ({self.start_time})"


class StudySession(models.Model):
    MEETING_TYPES = [
        ("in-person", "In Person"),
        ("online", "Online"),
    ]

    course_code = models.CharField(max_length=20)
    course_title = models.CharField(max_length=200)
    focus = models.TextField()
    meeting_type = models.CharField(max_length=20, choices=MEETING_TYPES)
    location = models.CharField(max_length=200)
    start_time = models.DateTimeField()
    duration_minutes = models.PositiveIntegerField()
    max_size = models.PositiveIntegerField()

    host = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="hosted_study_sessions",
    )
    attendees = models.ManyToManyField(
        settings.AUTH_USER_MODEL, related_name="attending_study_sessions", blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-start_time"]

    def __str__(self):
        return f"{self.course_code} - {self.focus}"


class SafetyCheckIn(models.Model):
    STATUS_CHOICES = [
        ("scheduled", "Scheduled"),
        ("checked-in", "Checked In"),
        ("missed", "Missed"),
        ("cancelled", "Cancelled"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="safety_checkins",
    )
    contact_name = models.CharField(max_length=120, blank=True)
    contact_phone = models.CharField(max_length=32, blank=True)
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default="scheduled"
    )
    scheduled_time = models.DateTimeField()
    location = models.CharField(max_length=200)
    notes = models.TextField(blank=True)

    checked_in_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-scheduled_time"]

    def __str__(self):
        return f"{self.user.username} - {self.scheduled_time} ({self.status})"

    def check_in(self):
        self.status = "checked-in"
        self.checked_in_at = now()
        self.save()
