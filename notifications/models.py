from django.contrib.auth import get_user_model
from django.db import models

User = get_user_model()


class Notification(models.Model):
    NOTIFICATION_TYPES = [
        ("match", "New Match"),
        ("message", "New Message"),
        ("like", "Someone Liked You"),
        ("super_like", "Someone Super Liked You"),
        ("profile_visit", "Profile Visit"),
        ("premium_expired", "Premium Expired"),
        ("payment_success", "Payment Successful"),
        ("payment_failed", "Payment Failed"),
    ]

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="notifications"
    )
    type = models.CharField(max_length=20, choices=NOTIFICATION_TYPES)
    title = models.CharField(max_length=100)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    data = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accounts_notification"
        managed = False
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.user.username} - {self.title}"
