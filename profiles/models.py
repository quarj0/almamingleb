from datetime import date, timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone
from cloudinary.models import CloudinaryField

from common.premium import PremiumFeatures


class ProfileTheme(models.Model):
    """Profile theme options for premium users"""

    name = models.CharField(max_length=50, unique=True)
    display_name = models.CharField(max_length=100)
    description = models.TextField(blank=True)

    # Theme colors
    primary_color = models.CharField(max_length=7)  
    secondary_color = models.CharField(max_length=7)
    accent_color = models.CharField(max_length=7)
    background_color = models.CharField(max_length=7)
    text_color = models.CharField(max_length=7)

    # Optional gradient colors
    gradient_start = models.CharField(max_length=7, blank=True)
    gradient_end = models.CharField(max_length=7, blank=True)

    # Optional background pattern
    background_pattern = models.CharField(max_length=255, blank=True)

    # Theme availability
    is_active = models.BooleanField(default=True)
    premium_only = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.display_name

    class Meta:
        ordering = ["name"]


class UserTheme(models.Model):
    """settings.AUTH_USER_MODEL's selected theme"""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="user_theme"
    )
    theme = models.ForeignKey(ProfileTheme, on_delete=models.SET_NULL, null=True)

    # Custom color overrides (if allowed)
    custom_primary_color = models.CharField(max_length=7, blank=True)
    custom_accent_color = models.CharField(max_length=7, blank=True)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username}'s theme"

    def get_theme_colors(self):
        """Get effective theme colors including any custom overrides"""
        colors = {
            "primary": (
                self.custom_primary_color or self.theme.primary_color
                if self.theme
                else "#000000"
            ),
            "secondary": self.theme.secondary_color if self.theme else "#ffffff",
            "accent": (
                self.custom_accent_color or self.theme.accent_color
                if self.theme
                else "#000000"
            ),
            "background": self.theme.background_color if self.theme else "#ffffff",
            "text": self.theme.text_color if self.theme else "#000000",
        }

        if self.theme and self.theme.gradient_start and self.theme.gradient_end:
            colors["gradient"] = {
                "start": self.theme.gradient_start,
                "end": self.theme.gradient_end,
            }

        return colors


university_choices = (
    ("ucc", "University of Cape Coast"),
    ("ug", "University of Ghana"),
    ("knust", "Kwame Nkrumah University of Science and Technology"),
    ("uew", "University of Education, Winneba"),
    ("umat", "University of Mines and Technology"),
    ("uds", "University of Development Studies"),
    ("upsa", "University of Professional Studies, Accra"),
    ("uenr", "University of Energy and Natural Resources"),
    ("uhas", "University of Health and Allied Sciences"),
    ("gimpa", "Ghana Institute of Management and Public Administration"),
    ("atu", "Accra Technical University"),
    ("ashesi", "Ashesi University"),
    ("central", "Central University"),
    ("kstu", "Kumasi Technical University"),
)


basic_information_choices = {
    "Program": (
        ("bsc-cs", "BSc. Computer Science"),
        ("bsc-it", "BSc. Information Technology"),
        ("bsc-ict", "BSc. Information and Communication Technology"),
        ("doctor", "Doctor of Medicine"),
        ("pharmacy", "Doctor of Pharmacy"),
        ("bsc-nursing", "BSc. Nursing"),
        ("bsc-midwifery", "BSc. Midwifery"),
        ("bsc-pa", "BSc. Physician Assistantship"),
        ("bsc-mlt", "BSc. Medical Laboratory Technology"),
        ("bsc-mit", "BSc. Medical Imaging Technology"),
        ("bsc-dietetics", "BSc. Dietetics"),
        ("bsc-physiotherapy", "BSc. Physiotherapy"),
        ("bsc-math", "BSc. Mathematics"),
        ("bsc-lt", "BSc. Laboratory Technology"),
        ("bsc-chem", "BSc. Chemistry"),
        ("bsc-physics", "BSc. Physics"),
        ("bsc-actsci", "BSc. Actuarial Science"),
        ("bsc-stats", "BSc. Statistics"),
        ("bsc-law", "BSc. Law"),
        ("ba-comms", "BA. Communication Studies"),
        ("bed-basic", "BEd. Basic Education"),
        ("bed-early", "BEd. Early Childhood Education"),
        ("ba-english", "BA. English"),
        ("ba-french", "BA. French"),
        ("ba-econ", "BA. Economics"),
        ("bed-social", "BEd. Social Studies"),
        ("bed-polsci", "BEd. Political Science"),
        ("ba-polsci", "BA. Political Science"),
        ("ba-sociology", "BA. Sociology"),
        ("bed-mgt", "BEd. Management"),
        ("bed-acc", "BEd. Accounting"),
        ("bed-math", "BEd. Mathematics"),
        ("bed-science", "BEd. Science"),
    ),
    "Level": (
        ("100", "100"),
        ("200", "200"),
        ("300", "300"),
        ("400", "400"),
    ),
    "Living": (
        ("hostel-friends", "Hostel with friends"),
        ("hall-friends", "Hall with friends"),
        ("hostel-alone", "Hostel alone"),
        ("hall-alone", "Hall alone"),
    ),
    "Height": (
        ("5'0''", "5' 0''"),
        ("5'1''", "5' 1''"),
        ("5'2''", "5' 2''"),
        ("5'3''", "5' 3''"),
        ("5'4''", "5' 4''"),
        ("5'5''", "5' 5''"),
        ("5'6''", "5' 6''"),
        ("5'7''", "5' 7''"),
        ("5'8''", "5' 8''"),
        ("5'9''", "5'9''"),
        ("5'10''", "5'10''"),
        ("5'11''", "5'11''"),
        ("6'0''", "6'0''"),
        ("6'1''", "6'1''"),
        ("6'2''", "6'2''"),
        ("6'3''", "6'3''"),
        ("6'4''", "6'4''"),
        ("6'5''", "6'5''"),
        ("6'6''", "6'6''"),
        ("6'7''", "6'7''"),
        ("6'8''", "6'8''"),
        ("6'9''", "6'9''"),
        ("6'10''", "6'10''"),
        ("6'11''", "6'11''"),
    ),
    "Religion": (
        ("christian", "Christian"),
        ("muslim", "Muslim"),
        ("traditional", "Traditional"),
        ("other", "Other"),
        ("not_religious", "Not Religious"),
    ),
    "Lifestyle": (
        ("non-smoker", "Non-smoker"),
        ("social-smoker", "Social smoker"),
        ("smoker", "Smoker"),
        ("non-drinker", "Non-drinker"),
        ("social-drinker", "Social drinker"),
        ("regular-drinker", "Regular drinker"),
    ),
    "Politics": (
        ("liberal", "Liberal"),
        ("moderate", "Moderate"),
        ("conservative", "Conservative"),
        ("not_political", "Not Political"),
    ),
}


class UserProfileViewers(models.Model):
    viewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="viewed_profiles",
    )
    viewed_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="viewed_by"
    )
    timestamp = models.DateTimeField(auto_now_add=True)
    is_incognito = models.BooleanField(default=False)

    class Meta:
        db_table = "accounts_userprofileviewers"
        managed = False
        unique_together = ["viewer", "viewed_user"]

    def __str__(self):
        return f"{self.viewer.username} viewed {self.viewed_user.username}"


class ProfileBoost(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profile_boosts",
    )
    start_time = models.DateTimeField(auto_now_add=True)
    end_time = models.DateTimeField()
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "accounts_profileboost"
        managed = False

    def save(self, *args, **kwargs):
        if not self.end_time:
            self.end_time = self.start_time + timedelta(minutes=30)
        super().save(*args, **kwargs)

    def is_currently_active(self):
        return self.is_active and self.end_time > timezone.now()

    def __str__(self):
        return f"{self.user.username} - Boost until {self.end_time}"


class UserProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile"
    )
    email = models.EmailField(max_length=255, unique=True, null=True, blank=True)
    university = models.CharField(max_length=255, choices=university_choices)
    gender = models.CharField(max_length=50, null=True)
    age = models.IntegerField(null=True, blank=True)
    profile_picture = CloudinaryField("image", null=True, blank=True)
    basic_information = models.TextField(null=True, blank=True)
    passions = models.TextField(null=True, blank=True)
    about_section = models.TextField(null=True, blank=True)
    gallery = CloudinaryField("image", null=True, blank=True)
    is_verified = models.BooleanField(default=False)
    verification_date = models.DateTimeField(null=True, blank=True)
    last_active = models.DateTimeField(auto_now=True)
    date_joined = models.DateTimeField(auto_now_add=True)
    daily_swipes_count = models.IntegerField(default=0)
    last_swipe_reset = models.DateField(auto_now_add=True)
    super_likes_remaining = models.IntegerField(default=1)
    boosts_remaining = models.IntegerField(default=0)
    incognito_mode = models.BooleanField(default=False)
    paystack_customer_code = models.CharField(max_length=100, blank=True, null=True)
    phone_number = models.CharField(max_length=20, blank=True, null=True)
    fernet_key = models.CharField(max_length=44, blank=True, null=True)
    usercoins = models.IntegerField(default=0)
    show_me_on_app = models.BooleanField(default=True)

    class Meta:
        db_table = "accounts_userprofile"
        managed = False

    @property
    def is_premium(self):
        try:
            from payment.models import PremiumSubscription

            subscription = PremiumSubscription.objects.filter(user=self.user).first()
            return subscription and subscription.is_active
        except Exception:
            return False

    def can_swipe(self):
        if self.last_swipe_reset < date.today():
            self.daily_swipes_count = 0
            self.last_swipe_reset = date.today()
            self.save(update_fields=["daily_swipes_count", "last_swipe_reset"])

        if PremiumFeatures.has_unlimited_swipes(self.user):
            return True

        daily_cap = PremiumFeatures.get_daily_swipe_cap(self.user)
        if daily_cap is None:
            return True

        return self.daily_swipes_count < daily_cap

    def reset_daily_limits(self):
        self.daily_swipes_count = 0
        super_like_quota = PremiumFeatures.get_super_like_quota(self.user)
        if super_like_quota is not None:
            self.super_likes_remaining = max(super_like_quota, 0)
        else:
            self.super_likes_remaining = self.super_likes_remaining or 0

        monthly_boosts = PremiumFeatures.get_monthly_boosts(self.user)
        if monthly_boosts:
            self.boosts_remaining = max(monthly_boosts, self.boosts_remaining or 0)

        self.save(
            update_fields=["daily_swipes_count", "super_likes_remaining", "boosts_remaining"]
        )

    def __str__(self):
        return self.user.username


class UserLocation(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="location"
    )
    latitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True
    )
    longitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True
    )
    city = models.CharField(max_length=100, blank=True)
    country = models.CharField(max_length=100, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "accounts_userlocation"
        managed = False

    def __str__(self):
        return f"{self.user.username} - {self.city}, {self.country}"


class Photo(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="photos"
    )
    image = models.ImageField(upload_to="user_photos/")
    is_profile_picture = models.BooleanField(default=False)
    order = models.PositiveIntegerField(default=0)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accounts_photo"
        managed = False
        ordering = ["order", "-uploaded_at"]

    def __str__(self):
        return f"{self.user.username} - Photo {self.order}"


class ProfileVerificationRequest(models.Model):
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("approved", "Approved"),
        ("rejected", "Rejected"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="verification_requests",
    )
    university_email = models.EmailField()
    student_id = models.CharField(max_length=120)
    attachment = models.FileField(
        upload_to="verification_uploads/", null=True, blank=True
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default="pending")
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Verification request for {self.user.username} ({self.status})"


class Interest(models.Model):
    name = models.CharField(max_length=50, unique=True)
    category = models.CharField(max_length=50)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = "accounts_interest"
        managed = False

    def __str__(self):
        return self.name


class UserInterest(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="interests"
    )
    interest = models.ForeignKey(Interest, on_delete=models.CASCADE)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accounts_userinterest"
        managed = False
        unique_together = ("user", "interest")


class Report(models.Model):
    REPORT_REASONS = [
        ("fake_profile", "Fake Profile"),
        ("inappropriate_photos", "Inappropriate Photos"),
        ("harassment", "Harassment"),
        ("spam", "Spam"),
        ("underage", "Underage"),
        ("other", "Other"),
    ]

    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reports_made"
    )
    reported_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="reports_received",
    )
    reason = models.CharField(max_length=50, choices=REPORT_REASONS)
    description = models.TextField(blank=True)
    is_resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = "accounts_report"
        managed = False

    def __str__(self):
        return f"Report: {self.reporter.username} -> {self.reported_user.username}"


class BlockedUser(models.Model):
    blocker = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="blocked_users"
    )
    blocked_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="blocked_by"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accounts_blockeduser"
        managed = False
        unique_together = ("blocker", "blocked_user")

    def __str__(self):
        return f"{self.blocker.username} blocked {self.blocked_user.username}"
