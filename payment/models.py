# payment/models.py
from django.db import models
from django.contrib.auth.models import User
import uuid
import json


class Payment(models.Model):
    PAYMENT_STATUS_CHOICES = [
        ('initiated', 'Initiated'),
        ('pending', 'Pending'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('cancelled', 'Cancelled'),
    ]

    PAYMENT_METHOD_CHOICES = [
        ('mtn_momo', 'MTN Mobile Money'),
        ('vodafone_cash', 'Vodafone Cash'),
        ('airteltigo_money', 'AirtelTigo Money'),
        ('card', 'Credit/Debit Card'),
    ]

    PAYMENT_TYPE_CHOICES = [
        ('coin_purchase', 'Coin Purchase'),
        ('subscription', 'Premium Subscription'),
        ('verification_badge', 'Verification Badge'),
        ('boost', 'Profile Boost'),
        ('super_like', 'Super Like'),
    ]

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='payments')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    reference = models.UUIDField(
        default=uuid.uuid4, unique=True, editable=False)
    status = models.CharField(
        max_length=20, choices=PAYMENT_STATUS_CHOICES, default='initiated')
    payment_method = models.CharField(
        max_length=20, choices=PAYMENT_METHOD_CHOICES, default='mtn_momo')
    payment_type = models.CharField(
        max_length=20, choices=PAYMENT_TYPE_CHOICES, default='coin_purchase')
    transaction_id = models.CharField(max_length=100, blank=True, null=True)
    phone_number = models.CharField(max_length=15, blank=True, null=True)

    # Store additional payment metadata as JSON
    metadata = models.JSONField(default=dict, blank=True)

    # Provider-specific fields
    provider_response = models.JSONField(default=dict, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'status']),
            models.Index(fields=['reference']),
            models.Index(fields=['transaction_id']),
        ]

    def __str__(self):
        return f"{self.user.username} - {self.payment_type} - {self.amount} - {self.status}"

    def get_metadata(self, key, default=None):
        """Helper method to get metadata values"""
        return self.metadata.get(key, default)

    def set_metadata(self, key, value):
        """Helper method to set metadata values"""
        self.metadata[key] = value
        self.save(update_fields=['metadata'])

    @property
    def is_successful(self):
        return self.status == 'completed'

    @property
    def is_pending(self):
        return self.status in ['initiated', 'pending']


class PaymentWebhook(models.Model):
    """Store webhook events from payment providers"""
    provider = models.CharField(
        max_length=50)  # 'mtn_momo', 'vodafone_cash', etc.
    event_type = models.CharField(max_length=100)
    reference_id = models.CharField(max_length=100)
    payload = models.JSONField()
    processed = models.BooleanField(default=False)
    payment = models.ForeignKey(
        Payment, on_delete=models.CASCADE, null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.provider} - {self.event_type} - {self.reference_id}"
