import uuid

from django.conf import settings
from django.db import models
from django.utils import timezone


class Student(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="student")
    name = models.CharField(max_length=120)
    university = models.CharField(max_length=160, blank=True)
    course = models.CharField(max_length=160, blank=True)
    year = models.CharField(max_length=40, blank=True, default="Year 1")
    dob = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=40, default="Prefer not to say")
    about = models.TextField(blank=True)
    passions = models.JSONField(default=list, blank=True)
    looking_for = models.CharField(max_length=40, default="All")
    prompt = models.CharField(max_length=200, blank=True)
    answer = models.TextField(blank=True)
    photo = models.TextField(blank=True)
    tone = models.CharField(max_length=16, default="clay")
    onboarded = models.BooleanField(default=False)
    plus_until = models.DateTimeField(null=True, blank=True)
    premium_until = models.DateTimeField(null=True, blank=True)
    hosted_month = models.CharField(max_length=7, blank=True)
    hosted_on = models.DateField(null=True, blank=True)
    circle_month = models.CharField(max_length=7, blank=True)
    super_on = models.DateField(null=True, blank=True)
    boosted_on = models.DateField(null=True, blank=True)
    sound = models.BooleanField(default=False)
    email_notices = models.JSONField(default=dict, blank=True)
    push_notices = models.JSONField(default=dict, blank=True)

    def __str__(self):
        return self.name

    def has_premium(self):
        return bool(self.premium_until and self.premium_until > timezone.now())

    def has_plus(self):
        if self.has_premium():
            return True
        return bool(self.plus_until and self.plus_until > timezone.now())


class Choice(models.Model):
    LIKE = "like"
    PASS = "pass"
    SUPER = "super"
    DECISIONS = [(LIKE, "Yes"), (PASS, "Not now"), (SUPER, "Priority introduction")]

    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="choices")
    other = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="choices_received")
    decision = models.CharField(max_length=12, choices=DECISIONS)
    at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["student", "other"], name="room_choice_once")]


class Block(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="blocks")
    other = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="blocked_by")
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["student", "other"], name="room_block_once")]


class Report(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="reports")
    other = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="reports_about")
    reason = models.CharField(max_length=80)
    note = models.TextField(blank=True)
    thread = models.JSONField(default=list, blank=True)
    at = models.DateTimeField(auto_now_add=True)


class ChatMessage(models.Model):
    TEXT = "text"
    IMAGE = "image"
    AUDIO = "audio"
    KINDS = [(TEXT, "Text"), (IMAGE, "Photo"), (AUDIO, "Voice note")]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sender = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="sent")
    recipient = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="received")
    body = models.TextField(blank=True)
    kind = models.CharField(max_length=12, choices=KINDS, default=TEXT)
    media = models.TextField(blank=True)
    duration_ms = models.PositiveIntegerField(null=True, blank=True)
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["sender", "at"])]


class Plan(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    host = models.ForeignKey(Student, null=True, blank=True, on_delete=models.SET_NULL, related_name="hosted_plans")
    title = models.CharField(max_length=160)
    campus = models.CharField(max_length=160)
    when_label = models.CharField(max_length=160)
    place = models.CharField(max_length=200)
    lit = models.CharField(max_length=200)
    leave_by = models.CharField(max_length=200)
    kind = models.CharField(max_length=40, default="Hangout")
    spots = models.PositiveIntegerField()
    detail = models.TextField(blank=True)
    plus_only = models.BooleanField(default=False)
    opens_on = models.DateField(null=True, blank=True)
    phase = models.CharField(max_length=16, default="open")
    slug = models.SlugField(max_length=80, unique=True, null=True, blank=True)
    catalog = models.BooleanField(default=False)


class Going(models.Model):
    plan = models.ForeignKey(Plan, on_delete=models.CASCADE, related_name="rsvps")
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="going")
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["plan", "student"], name="room_going_once")]


class SeatHold(models.Model):
    plan = models.ForeignKey(Plan, on_delete=models.CASCADE, related_name="holds")
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="holds")
    until = models.DateTimeField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["plan", "student"], name="room_hold_once")]


class Circle(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    host = models.ForeignKey(Student, null=True, blank=True, on_delete=models.SET_NULL, related_name="hosted_circles")
    title = models.CharField(max_length=160)
    detail = models.TextField()
    campus = models.CharField(max_length=160, blank=True)
    subject = models.CharField(max_length=80, blank=True)
    slug = models.SlugField(max_length=80, unique=True, null=True, blank=True)
    catalog = models.BooleanField(default=False)


class CircleMember(models.Model):
    circle = models.ForeignKey(Circle, on_delete=models.CASCADE, related_name="memberships")
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="circles")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["circle", "student"], name="room_circle_once")]


class PasswordReset(models.Model):
    email = models.EmailField()
    code = models.CharField(max_length=6)
    expires_at = models.DateTimeField()
    used = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)


class Charge(models.Model):
    PLUS = "plus"
    PREMIUM = "premium"
    PLANS = [(PLUS, "Alma Plus"), (PREMIUM, "Alma Premium")]
    PENDING = "pending"
    PAID = "paid"
    FAILED = "failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference = models.CharField(max_length=100, unique=True)
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="charges")
    plan = models.CharField(max_length=16, choices=PLANS)
    amount_pesewas = models.PositiveIntegerField()
    phone = models.CharField(max_length=20, blank=True)
    status = models.CharField(max_length=16, default=PENDING)
    paid_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class Save(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="saves")
    other = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="saved_by")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["student", "other"], name="room_save_once")]


class ThreadFlag(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="thread_flags")
    other = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="flagged_by")
    muted = models.BooleanField(default=False)
    archived = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["student", "other"], name="room_thread_once")]


class ProfileView(models.Model):
    viewer = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="views_made")
    person = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="views_received")
    at = models.DateTimeField(auto_now_add=True)
    quiet = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["viewer", "person"], name="room_view_once")]


class EventMark(models.Model):
    plan = models.ForeignKey(Plan, on_delete=models.CASCADE, related_name="marks")
    source = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="marks_sent")
    target = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="marks_received")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["plan", "source"], name="room_mark_once")]


class DayCounter(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE, related_name="days")
    day = models.DateField()
    choices = models.PositiveIntegerField(default=0)
    rewinds = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["student", "day"], name="room_day_once")]
