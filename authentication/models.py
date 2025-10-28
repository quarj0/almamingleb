from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db import models
from django.utils import timezone

User = get_user_model()


class EmailVerification(models.Model):
    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name="email_verification"
    )
    otp = models.CharField(max_length=6, blank=True, null=True)
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "accounts_emailverification"
        verbose_name = "Email verification"
        verbose_name_plural = "Email verifications"
        managed = False

    def save(self, *args, **kwargs):
        if not self.expires_at and self.otp:
            self.expires_at = timezone.now() + timedelta(minutes=5)
        super().save(*args, **kwargs)

    def is_expired(self):
        return timezone.now() > self.expires_at if self.expires_at else False

    def __str__(self):
        status = "Verified" if self.is_verified else "Pending"
        return f"{self.user.username} - {status}"
