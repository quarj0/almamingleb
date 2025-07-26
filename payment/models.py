# payment/models.py
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta
import uuid
import json


class PremiumTier(models.Model):
    """Premium subscription tiers"""
    TIER_CHOICES = [
        ('basic', 'Basic Premium'),
        ('enhanced', 'Enhanced Matching'),
        ('premium_plus', 'Premium Plus'),
    ]

    name = models.CharField(max_length=50, choices=TIER_CHOICES, unique=True)
    display_name = models.CharField(max_length=100)  # For display purposes
    description = models.TextField()
    monthly_price = models.DecimalField(
        max_digits=8, decimal_places=2)  # In GHS
    annual_price = models.DecimalField(
        max_digits=8, decimal_places=2)   # In GHS
    features = models.JSONField(default=dict)  # Store features as JSON
    is_active = models.BooleanField(default=True)

    # Paystack plan codes (will be populated when plans are created)
    paystack_monthly_plan = models.CharField(
        max_length=100, blank=True, null=True)
    paystack_annual_plan = models.CharField(
        max_length=100, blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.display_name or self.get_name_display()

    def get_price(self, billing_cycle):
        """Get price based on billing cycle"""
        return self.monthly_price if billing_cycle == 'monthly' else self.annual_price


class PremiumSubscription(models.Model):
    """User premium subscriptions"""
    BILLING_CHOICES = [
        ('monthly', 'Monthly'),
        ('annual', 'Annual'),
    ]

    STATUS_CHOICES = [
        ('active', 'Active'),
        ('cancelled', 'Cancelled'),
        ('expired', 'Expired'),
        ('pending', 'Pending'),
        ('failed', 'Payment Failed'),
    ]

    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name='premium_subscription')
    tier = models.ForeignKey(PremiumTier, on_delete=models.CASCADE)
    billing_cycle = models.CharField(max_length=10, choices=BILLING_CHOICES)
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default='pending')

    # Subscription dates
    start_date = models.DateTimeField(default=timezone.now)
    end_date = models.DateTimeField()
    next_billing_date = models.DateTimeField(null=True, blank=True)

    # Paystack subscription details
    paystack_subscription_code = models.CharField(
        max_length=100, blank=True, null=True)
    paystack_customer_code = models.CharField(
        max_length=100, blank=True, null=True)
    paystack_plan_code = models.CharField(
        max_length=100, blank=True, null=True)

    # Settings
    auto_renew = models.BooleanField(default=True)

    # Tracking
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=['user', 'status']),
            models.Index(fields=['status', 'end_date']),
        ]

    def __str__(self):
        return f"{self.user.username} - {self.tier.display_name} ({self.status})"

    @property
    def is_active(self):
        """Check if subscription is currently active"""
        return self.status == 'active' and self.end_date > timezone.now()

    def days_remaining(self):
        """Get days remaining in subscription"""
        if self.is_active:
            return (self.end_date - timezone.now()).days
        return 0

    def extend_subscription(self, days=30):
        """Extend subscription by specified days"""
        if self.billing_cycle == 'monthly':
            self.end_date = timezone.now() + timedelta(days=30)
        else:
            self.end_date = timezone.now() + timedelta(days=365)
        self.save()


class Payment(models.Model):
    """Payment transactions"""
    PAYMENT_STATUS_CHOICES = [
        ('initiated', 'Initiated'),
        ('pending', 'Pending'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('cancelled', 'Cancelled'),
        ('abandoned', 'Abandoned'),
    ]

    PAYMENT_METHOD_CHOICES = [
        ('mtn_momo', 'MTN Mobile Money'),
        ('vodafone_cash', 'Vodafone Cash'),
        ('airteltigo_money', 'AirtelTigo Money'),
        ('card', 'Credit/Debit Card'),
        ('bank_transfer', 'Bank Transfer'),
    ]

    PAYMENT_TYPE_CHOICES = [
        ('coin_purchase', 'Coin Purchase'),
        ('subscription', 'Premium Subscription'),
        ('verification_badge', 'Verification Badge'),
        ('boost', 'Profile Boost'),
        ('super_like', 'Super Like Pack'),
        ('extra_photos', 'Extra Photo Slots'),
    ]

    # Basic payment info
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='payments')
    amount = models.DecimalField(
        max_digits=10, decimal_places=2)  # Amount in GHS
    currency = models.CharField(max_length=3, default='GHS')
    reference = models.UUIDField(
        default=uuid.uuid4, unique=True, editable=False)

    # Payment details
    status = models.CharField(
        max_length=20, choices=PAYMENT_STATUS_CHOICES, default='initiated')
    payment_method = models.CharField(
        max_length=20, choices=PAYMENT_METHOD_CHOICES)
    payment_type = models.CharField(
        max_length=20, choices=PAYMENT_TYPE_CHOICES)

    # Contact info
    phone_number = models.CharField(max_length=15, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)

    # Paystack specific fields
    paystack_reference = models.CharField(
        max_length=100, blank=True, null=True)
    paystack_access_code = models.CharField(
        max_length=100, blank=True, null=True)
    authorization_code = models.CharField(
        max_length=100, blank=True, null=True)
    paystack_transaction_id = models.CharField(
        max_length=100, blank=True, null=True)

    # Related models
    subscription = models.ForeignKey(
        PremiumSubscription, on_delete=models.SET_NULL, null=True, blank=True)

    # Additional data
    metadata = models.JSONField(default=dict, blank=True)
    provider_response = models.JSONField(default=dict, blank=True)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'status']),
            models.Index(fields=['reference']),
            models.Index(fields=['paystack_reference']),
            models.Index(fields=['status', 'payment_type']),
        ]

    def __str__(self):
        return f"{self.user.username} - {self.get_payment_type_display()} - ₵{self.amount} - {self.status}"

    @property
    def is_successful(self):
        return self.status == 'completed'

    @property
    def is_pending(self):
        return self.status in ['initiated', 'pending']

    def get_metadata(self, key, default=None):
        """Helper method to get metadata values"""
        return self.metadata.get(key, default)

    def set_metadata(self, key, value):
        """Helper method to set metadata values"""
        self.metadata[key] = value
        self.save(update_fields=['metadata'])

    def mark_completed(self):
        """Mark payment as completed"""
        self.status = 'completed'
        self.completed_at = timezone.now()
        self.save()

    def mark_failed(self, reason=None):
        """Mark payment as failed"""
        self.status = 'failed'
        if reason:
            self.set_metadata('failure_reason', reason)
        self.save()


class PaymentWebhook(models.Model):
    """Store webhook events from Paystack"""
    # Webhook details
    event_type = models.CharField(max_length=100)  # e.g., 'charge.success'
    paystack_reference = models.CharField(max_length=100)

    # Webhook data
    payload = models.JSONField()
    signature = models.CharField(max_length=255)  # For verification

    # Processing status
    processed = models.BooleanField(default=False)
    processing_attempts = models.IntegerField(default=0)

    # Related payment
    payment = models.ForeignKey(
        Payment, on_delete=models.CASCADE, null=True, blank=True)

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['paystack_reference']),
            models.Index(fields=['event_type', 'processed']),
        ]

    def __str__(self):
        return f"Webhook: {self.event_type} - {self.paystack_reference}"

    def mark_processed(self):
        """Mark webhook as processed"""
        self.processed = True
        self.processed_at = timezone.now()
        self.save()


class CoinPackage(models.Model):
    """Coin purchase packages"""
    name = models.CharField(max_length=100)
    coins = models.IntegerField()
    price = models.DecimalField(max_digits=8, decimal_places=2)  # In GHS
    # Extra coins for larger packages
    bonus_coins = models.IntegerField(default=0)
    is_active = models.BooleanField(default=True)
    sort_order = models.IntegerField(default=0)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['sort_order', 'price']

    def __str__(self):
        total_coins = self.coins + self.bonus_coins
        return f"{self.name} - {total_coins} coins - ₵{self.price}"

    @property
    def total_coins(self):
        return self.coins + self.bonus_coins


class OneTimePurchase(models.Model):
    """One-time purchases like verification badges, boosts, etc."""
    PURCHASE_TYPES = [
        ('verification_badge', 'Verification Badge'),
        ('extra_photos', 'Extra Photo Slots'),
        ('profile_boost', 'Profile Boost'),
        ('super_likes', 'Super Likes Pack'),
        ('spotlight', 'Spotlight Feature'),
    ]

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='purchases')
    purchase_type = models.CharField(max_length=50, choices=PURCHASE_TYPES)
    amount = models.DecimalField(max_digits=8, decimal_places=2)
    # For packs (e.g., 5 super likes)
    quantity = models.IntegerField(default=1)

    # Payment reference
    payment = models.OneToOneField(
        Payment, on_delete=models.CASCADE, related_name='purchase')

    # Purchase status
    is_active = models.BooleanField(default=True)
    expires_at = models.DateTimeField(
        null=True, blank=True)  # For time-limited purchases

    # Additional purchase data
    metadata = models.JSONField(default=dict, blank=True)

    purchased_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-purchased_at']

    def __str__(self):
        return f"{self.user.username} - {self.get_purchase_type_display()}"

    @property
    def is_expired(self):
        if self.expires_at:
            return timezone.now() > self.expires_at
        return False

    def activate(self):
        """Activate the purchase and apply benefits"""
        if self.purchase_type == 'verification_badge':
            profile = self.user.profile
            profile.is_verified = True
            profile.verification_date = timezone.now()
            profile.save()

        elif self.purchase_type == 'super_likes':
            profile = self.user.profile
            profile.super_likes_remaining += self.quantity
            profile.save()

        elif self.purchase_type == 'profile_boost':
            profile = self.user.profile
            profile.boosts_remaining += self.quantity
            profile.save()

        self.is_active = True
        self.save()


class PaymentSettings(models.Model):
    """Global payment settings"""
    # Mobile Money API credentials (encrypted)
    mtn_momo_api_key = models.CharField(max_length=255, blank=True, null=True)
    vodafone_api_key = models.CharField(max_length=255, blank=True, null=True)
    airteltigo_api_key = models.CharField(
        max_length=255, blank=True, null=True)

    # Paystack settings
    paystack_public_key = models.CharField(
        max_length=255, blank=True, null=True)
    paystack_secret_key = models.CharField(
        max_length=255, blank=True, null=True)
    paystack_webhook_secret = models.CharField(
        max_length=255, blank=True, null=True)

    # General settings
    default_currency = models.CharField(max_length=3, default='GHS')
    minimum_coin_purchase = models.DecimalField(
        max_digits=6, decimal_places=2, default=5.00)

    # Transaction fees (if any)
    mobile_money_fee_percentage = models.DecimalField(
        max_digits=5, decimal_places=2, default=0.00)
    card_fee_percentage = models.DecimalField(
        max_digits=5, decimal_places=2, default=0.00)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Payment Settings"
        verbose_name_plural = "Payment Settings"

    def __str__(self):
        return "Payment Settings"
