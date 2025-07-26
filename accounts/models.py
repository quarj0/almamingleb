from datetime import timedelta
from django.utils import timezone
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta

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

# Premium subscription models


class PremiumTier(models.Model):
    TIER_CHOICES = (
        ('basic', 'Basic'),
        ('enhanced', 'Enhanced Matching'),
        ('premium_plus', 'Premium Plus'),
    )
    name = models.CharField(max_length=50, choices=TIER_CHOICES, unique=True)
    monthly_price = models.DecimalField(max_digits=6, decimal_places=2)
    annual_price = models.DecimalField(max_digits=6, decimal_places=2)
    features = models.TextField(help_text="JSON list of features")
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.get_name_display()


class PremiumSubscription(models.Model):
    BILLING_CHOICES = (
        ('monthly', 'Monthly'),
        ('annual', 'Annual'),
    )
    STATUS_CHOICES = (
        ('active', 'Active'),
        ('cancelled', 'Cancelled'),
        ('expired', 'Expired'),
        ('payment_failed', 'Payment Failed'),
    )

    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name='premium_subscription')
    tier = models.ForeignKey(PremiumTier, on_delete=models.CASCADE)
    billing_cycle = models.CharField(max_length=10, choices=BILLING_CHOICES)
    status = models.CharField(
        max_length=20, choices=STATUS_CHOICES, default='active')
    start_date = models.DateTimeField(default=timezone.now)
    end_date = models.DateTimeField()
    stripe_subscription_id = models.CharField(
        max_length=255, blank=True, null=True)
    auto_renew = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username} - {self.tier.name}"

    @property
    def is_active(self):
        return self.status == 'active' and self.end_date > timezone.now()

    def days_remaining(self):
        if self.is_active:
            return (self.end_date - timezone.now()).days
        return 0


class OneTimePurchase(models.Model):
    PURCHASE_TYPES = (
        ('verification_badge', 'Verification Badge'),
        ('extra_photos', 'Extra Photo Slots'),
        ('profile_theme', 'Profile Theme'),
        ('super_likes', 'Super Likes Pack'),
    )

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='purchases')
    purchase_type = models.CharField(max_length=50, choices=PURCHASE_TYPES)
    amount = models.DecimalField(max_digits=6, decimal_places=2)
    stripe_payment_intent_id = models.CharField(max_length=255)
    purchased_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)
    # Store extra data like theme colors, etc.
    metadata = models.JSONField(default=dict, blank=True)

    def __str__(self):
        return f"{self.user.username} - {self.get_purchase_type_display()}"

# Enhanced UserProfile model


<<<<<<< HEAD
=======
class UserProfile(models.Model):
    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name='profile')
    email = models.EmailField(
        max_length=255, unique=True, null=True, blank=True)
    university = models.CharField(max_length=255, choices=university_choices)
    gender = models.CharField(max_length=50, null=True)
    profile_picture = models.ImageField(
        upload_to='profile_pictures/', null=True, blank=True)
    basic_information = models.TextField(null=True, blank=True)
    passions = models.TextField(null=True, blank=True)
    about_section = models.TextField(null=True, blank=True)
    gallery = models.ImageField(upload_to='galleries/', null=True, blank=True)
    fernet_key = models.CharField(max_length=44, blank=True, null=True)
    usercoins = models.IntegerField(default=0)

    # Enhanced profile fields for premium users
    religion = models.CharField(
        max_length=50, choices=basic_information_choices['Religion'], blank=True, null=True)
    lifestyle = models.CharField(
        max_length=50, choices=basic_information_choices['Lifestyle'], blank=True, null=True)
    politics = models.CharField(
        max_length=50, choices=basic_information_choices['Politics'], blank=True, null=True)
    height = models.CharField(
        max_length=10, choices=basic_information_choices['Height'], blank=True, null=True)

    # Premium features
    is_verified = models.BooleanField(default=False)
    verification_date = models.DateTimeField(null=True, blank=True)
    extra_photo_slots = models.IntegerField(
        default=0)  # Additional photo slots purchased
    profile_theme = models.CharField(max_length=50, default='default')

    # Usage tracking for premium features
    daily_swipes_count = models.IntegerField(default=0)
    daily_searches_count = models.IntegerField(default=0)
    super_likes_remaining = models.IntegerField(default=0)
    last_swipe_reset = models.DateField(default=timezone.now)
    last_search_reset = models.DateField(default=timezone.now)

    # Privacy settings
    incognito_mode = models.BooleanField(default=False)
    show_online_status = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.user.username

    @property
    def is_premium(self):
        return hasattr(self.user, 'premium_subscription') and self.user.premium_subscription.is_active

    @property
    def premium_tier(self):
        if self.is_premium:
            return self.user.premium_subscription.tier.name
        return 'basic'

    def reset_daily_limits_if_needed(self):
        today = timezone.now().date()
        if self.last_swipe_reset < today:
            self.daily_swipes_count = 0
            self.last_swipe_reset = today
        if self.last_search_reset < today:
            self.daily_searches_count = 0
            self.last_search_reset = today
        self.save()

    def can_swipe(self):
        self.reset_daily_limits_if_needed()
        if self.is_premium:
            return True  # Unlimited for premium users
        return self.daily_swipes_count < 20  # Free users limited to 20 swipes

    def can_search(self):
        self.reset_daily_limits_if_needed()
        if self.is_premium:
            return True  # Unlimited for premium users
        return self.daily_searches_count < 10  # Free users limited to 10 searches


class EmailVerification(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    otp = models.CharField(max_length=6, blank=True, null=True)
    is_verified = models.BooleanField(default=False)


>>>>>>> fb882a7f7aca29443ec49440d4b7f90517494c1e
class UserProfileViewers(models.Model):
    viewer = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="viewed_profiles")
    viewed_user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="viewed_by")
    timestamp = models.DateTimeField(auto_now_add=True)
    is_incognito = models.BooleanField(default=False)  # Track incognito views

    class Meta:
        unique_together = ['viewer', 'viewed_user']

    def __str__(self):
        return f"{self.viewer.username} viewed {self.viewed_user.username}"


class Favorite(models.Model):
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="favorites")
    favorite_user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="favorited_by")
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['user', 'favorite_user']

    def __str__(self):
        return f"{self.user.username} favorited {self.favorite_user.username}"


<<<<<<< HEAD
class PremiumTier(models.Model):
    name = models.CharField(max_length=50)
    description = models.TextField()
    monthly_price = models.DecimalField(max_digits=6, decimal_places=2)
    annual_price = models.DecimalField(max_digits=6, decimal_places=2)
    features = models.JSONField(default=dict)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class PremiumSubscription(models.Model):
    BILLING_CHOICES = [
        ('monthly', 'Monthly'),
        ('annual', 'Annual'),
    ]

    STATUS_CHOICES = [
        ('active', 'Active'),
        ('canceled', 'Canceled'),
        ('expired', 'Expired'),
        ('pending', 'Pending'),
    ]

    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name='premium_subscription')
    tier = models.ForeignKey(PremiumTier, on_delete=models.CASCADE)
    billing_cycle = models.CharField(max_length=10, choices=BILLING_CHOICES)
    status = models.CharField(
        max_length=10, choices=STATUS_CHOICES, default='pending')
    start_date = models.DateTimeField(auto_now_add=True)
    end_date = models.DateTimeField()
    auto_renew = models.BooleanField(default=True)
    stripe_subscription_id = models.CharField(
        max_length=255, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def is_active(self):
        return self.status == 'active' and self.end_date > timezone.now()

    def __str__(self):
        return f"{self.user.username} - {self.tier.name}"


class Like(models.Model):
    LIKE_TYPES = [
        ('regular', 'Regular'),
        ('super', 'Super Like'),
    ]
=======
class Like(models.Model):
    LIKE_TYPES = (
        ('regular', 'Regular Like'),
        ('super', 'Super Like'),
    )
>>>>>>> fb882a7f7aca29443ec49440d4b7f90517494c1e

    liker = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='given_likes')
    liked_user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='received_likes')
    like_type = models.CharField(
        max_length=10, choices=LIKE_TYPES, default='regular')
<<<<<<< HEAD
    is_match = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('liker', 'liked_user')

    def __str__(self):
        return f"{self.liker.username} {'super ' if self.like_type == 'super' else ''}liked {self.liked_user.username}"


class Match(models.Model):
    """
    Represents a match between two users.

    Attributes:
        user1 (User): The first user in the match.
        user2 (User): The second user in the match.
        is_active (bool): Indicates if the match is currently active.
        created_at (datetime): The timestamp when the match was created.

    Meta:
        unique_together: Ensures that each pair of users can only have one match.

    Methods:
        __str__(): Returns a string representation of the match, showing both usernames.
    """
=======
    timestamp = models.DateTimeField(auto_now_add=True)
    # True if both users liked each other
    is_match = models.BooleanField(default=False)

    class Meta:
        unique_together = ['liker', 'liked_user']

    def __str__(self):
        return f"{self.liker.username} {self.like_type} liked {self.liked_user.username}"


class Match(models.Model):
>>>>>>> fb882a7f7aca29443ec49440d4b7f90517494c1e
    user1 = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='matches_as_user1')
    user2 = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='matches_as_user2')
<<<<<<< HEAD
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user1', 'user2')
=======
    matched_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ['user1', 'user2']
>>>>>>> fb882a7f7aca29443ec49440d4b7f90517494c1e

    def __str__(self):
        return f"Match: {self.user1.username} & {self.user2.username}"


<<<<<<< HEAD
class ProfileBoost(models.Model):
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='profile_boosts')
    start_time = models.DateTimeField(auto_now_add=True)
    end_time = models.DateTimeField()
    is_active = models.BooleanField(default=True)

    def save(self, *args, **kwargs):
        if not self.end_time:
            self.end_time = self.start_time + timedelta(minutes=30)
        super().save(*args, **kwargs)

    def is_currently_active(self):
        return self.is_active and self.end_time > timezone.now()

    def __str__(self):
        return f"{self.user.username} - Boost until {self.end_time}"


class UserPreferences(models.Model):
    GENDER_PREFERENCES = [
        ('male', 'Men'),
        ('female', 'Women'),
        ('both', 'Everyone'),
    ]

    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name='preferences')
    interested_in = models.CharField(
        max_length=10, choices=GENDER_PREFERENCES, default='both')
    min_age = models.IntegerField(default=18)
    max_age = models.IntegerField(default=35)
    max_distance = models.IntegerField(default=50)  # in kilometers
    show_me_on_app = models.BooleanField(default=True)
    incognito_mode = models.BooleanField(default=False)
    notifications_matches = models.BooleanField(default=True)
    notifications_messages = models.BooleanField(default=True)
    notifications_likes = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username} preferences"


class SwipeHistory(models.Model):
    ACTION_CHOICES = [
        ('like', 'Like'),
        ('pass', 'Pass'),
        ('super_like', 'Super Like'),
    ]

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='swipe_history')
    swiped_user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='swiped_by')
    action = models.CharField(max_length=15, choices=ACTION_CHOICES)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'swiped_user')

    def __str__(self):
        return f"{self.user.username} {self.action} {self.swiped_user.username}"


class Report(models.Model):
    REPORT_REASONS = [
        ('fake_profile', 'Fake Profile'),
        ('inappropriate_photos', 'Inappropriate Photos'),
        ('harassment', 'Harassment'),
        ('spam', 'Spam'),
        ('underage', 'Underage'),
        ('other', 'Other'),
    ]

    reporter = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='reports_made')
    reported_user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='reports_received')
    reason = models.CharField(max_length=50, choices=REPORT_REASONS)
    description = models.TextField(blank=True)
    is_resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(blank=True, null=True)

    def __str__(self):
        return f"Report: {self.reporter.username} -> {self.reported_user.username}"


class BlockedUser(models.Model):
    blocker = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='blocked_users')
    blocked_user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='blocked_by')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('blocker', 'blocked_user')

    def __str__(self):
        return f"{self.blocker.username} blocked {self.blocked_user.username}"


class UserProfile(models.Model):
    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name='profile')
    email = models.EmailField(
        max_length=255, unique=True, null=True, blank=True)
    university = models.CharField(max_length=255, choices=university_choices)
    gender = models.CharField(max_length=50, null=True)
    age = models.IntegerField(null=True, blank=True)

    # Profile content
    profile_picture = models.ImageField(
        upload_to='profile_pictures/', null=True, blank=True)
    basic_information = models.TextField(null=True, blank=True)
    passions = models.TextField(null=True, blank=True)
    about_section = models.TextField(null=True, blank=True)
    gallery = models.ImageField(upload_to='galleries/', null=True, blank=True)

    # Verification and premium status
    is_verified = models.BooleanField(default=False)
    verification_date = models.DateTimeField(
        null=True, blank=True)

    # Activity tracking
    last_active = models.DateTimeField(auto_now=True)
    date_joined = models.DateTimeField(auto_now_add=True)

    # Premium features usage
    daily_swipes_count = models.IntegerField(default=0)
    last_swipe_reset = models.DateField(auto_now_add=True)
    super_likes_remaining = models.IntegerField(default=1)
    boosts_remaining = models.IntegerField(default=0)

    # Settings
    incognito_mode = models.BooleanField(default=False)

    # Existing fields
    fernet_key = models.CharField(max_length=44, blank=True, null=True)
    usercoins = models.IntegerField(default=0)

    @property
    def is_premium(self):
        """Check if user has active premium subscription"""
        try:
            return self.user.premium_subscription.is_active()
        except:
            return False

    def can_swipe(self):
        """Check if user can perform more swipes today"""
        from datetime import date

        # Reset daily count if it's a new day
        if self.last_swipe_reset < date.today():
            self.daily_swipes_count = 0
            self.last_swipe_reset = date.today()
            self.save()

        # Premium users have unlimited swipes
        if self.is_premium:
            return True

        # Free users limited to 50 swipes per day
        return self.daily_swipes_count < 50

    def reset_daily_limits(self):
        """Reset daily limits (called by daily cron job)"""
        self.daily_swipes_count = 0
        self.super_likes_remaining = 1
        self.save()

    def __str__(self):
        return self.user.username


=======
>>>>>>> fb882a7f7aca29443ec49440d4b7f90517494c1e
class Message(models.Model):
    sender = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='sent_messages')
    recipient = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='received_messages')
    content = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ('timestamp',)

<<<<<<< HEAD
    def mark_as_read(self):
        if not self.is_read:
            self.is_read = True
            self.read_at = timezone.now()
            self.save()

    def __str__(self):
        return f"{self.sender.username} -> {self.recipient.username}: {self.content[:50]}"


class UserLocation(models.Model):
    """Store user location for distance-based matching"""
    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name='location')
    latitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True)
    city = models.CharField(max_length=100, blank=True)
    country = models.CharField(max_length=100, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.username} - {self.city}, {self.country}"


class Photo(models.Model):
    """Separate model for multiple photos per user"""
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='photos')
    image = models.ImageField(upload_to='user_photos/')
    is_profile_picture = models.BooleanField(default=False)
    order = models.PositiveIntegerField(default=0)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['order', '-uploaded_at']

    def __str__(self):
        return f"{self.user.username} - Photo {self.order}"


class Interest(models.Model):
    """Predefined interests for better matching"""
    name = models.CharField(max_length=50, unique=True)
    # e.g., 'sports', 'music', 'hobbies'
    category = models.CharField(max_length=50)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class UserInterest(models.Model):
    """Many-to-many relationship between users and interests"""
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='interests')
    interest = models.ForeignKey(Interest, on_delete=models.CASCADE)
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('user', 'interest')


class Notification(models.Model):
    NOTIFICATION_TYPES = [
        ('match', 'New Match'),
        ('message', 'New Message'),
        ('like', 'Someone Liked You'),
        ('super_like', 'Someone Super Liked You'),
        ('profile_visit', 'Profile Visit'),
        ('premium_expired', 'Premium Expired'),
    ]

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='notifications')
    type = models.CharField(max_length=20, choices=NOTIFICATION_TYPES)
    title = models.CharField(max_length=100)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    data = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.user.username} - {self.title}"


class AppSettings(models.Model):
    """Global app settings"""
    key = models.CharField(max_length=100, unique=True)
    value = models.TextField()
    description = models.TextField(blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.key


class EmailVerification(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    otp = models.CharField(max_length=6, blank=True, null=True)
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(null=True, blank=True)

    def save(self, *args, **kwargs):
        if not self.expires_at and self.otp:
            self.expires_at = timezone.now() + timedelta(minutes=5)
        super().save(*args, **kwargs)

    def is_expired(self):
        return timezone.now() > self.expires_at if self.expires_at else False

    def __str__(self):
        return f"{self.user.username} - {'Verified' if self.is_verified else 'Pending'}"
=======
    def __str__(self):
        return f"Message from {self.sender.username} to {self.recipient.username}"


class ProfileBoost(models.Model):
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='boosts')
    started_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return f"Boost for {self.user.username}"

    @property
    def is_expired(self):
        return timezone.now() > self.expires_at


class UserPreferences(models.Model):
    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name='preferences')
    min_age = models.IntegerField(default=18)
    max_age = models.IntegerField(default=30)
    preferred_gender = models.CharField(max_length=50, blank=True)
    preferred_universities = models.JSONField(default=list, blank=True)
    preferred_programs = models.JSONField(default=list, blank=True)
    max_distance = models.IntegerField(default=50)  # in km

    # Premium preference filters
    preferred_height_min = models.CharField(
        max_length=10, choices=basic_information_choices['Height'], blank=True, null=True)
    preferred_height_max = models.CharField(
        max_length=10, choices=basic_information_choices['Height'], blank=True, null=True)
    preferred_religion = models.JSONField(default=list, blank=True)
    preferred_lifestyle = models.JSONField(default=list, blank=True)
    preferred_politics = models.JSONField(default=list, blank=True)

    def __str__(self):
        return f"Preferences for {self.user.username}"
>>>>>>> fb882a7f7aca29443ec49440d4b7f90517494c1e
