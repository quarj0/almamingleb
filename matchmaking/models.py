from django.contrib.auth import get_user_model
from django.db import models

User = get_user_model()


class Favorite(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="favorites")
    favorite_user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="favorited_by"
    )
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accounts_favorite"
        managed = False
        unique_together = ("user", "favorite_user")

    def __str__(self):
        return f"{self.user.username} favorited {self.favorite_user.username}"


class Like(models.Model):
    LIKE_TYPES = [
        ("regular", "Regular"),
        ("super", "Super Like"),
    ]

    liker = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="given_likes"
    )
    liked_user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="received_likes"
    )
    like_type = models.CharField(max_length=10, choices=LIKE_TYPES, default="regular")
    is_match = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accounts_like"
        managed = False
        unique_together = ("liker", "liked_user")

    def __str__(self):
        prefix = "super " if self.like_type == "super" else ""
        return f"{self.liker.username} {prefix}liked {self.liked_user.username}"


class Match(models.Model):
    user1 = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="matches_as_user1"
    )
    user2 = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="matches_as_user2"
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accounts_match"
        managed = False
        unique_together = ("user1", "user2")

    def __str__(self):
        return f"Match: {self.user1.username} & {self.user2.username}"


class UserPreferences(models.Model):
    GENDER_PREFERENCES = [
        ("male", "Men"),
        ("female", "Women"),
        ("both", "Everyone"),
    ]

    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name="preferences"
    )
    interested_in = models.CharField(
        max_length=10, choices=GENDER_PREFERENCES, default="both"
    )
    min_age = models.IntegerField(default=18)
    max_age = models.IntegerField(default=35)
    max_distance = models.IntegerField(default=50)
    show_me_on_app = models.BooleanField(default=True)
    incognito_mode = models.BooleanField(default=False)
    notifications_matches = models.BooleanField(default=True)
    notifications_messages = models.BooleanField(default=True)
    notifications_likes = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "accounts_userpreferences"
        managed = False

    def __str__(self):
        return f"{self.user.username} preferences"


class SwipeHistory(models.Model):
    ACTION_CHOICES = [
        ("like", "Like"),
        ("pass", "Pass"),
        ("super_like", "Super Like"),
    ]

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="swipe_history"
    )
    swiped_user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="swiped_by"
    )
    action = models.CharField(max_length=15, choices=ACTION_CHOICES)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "accounts_swipehistory"
        managed = False
        unique_together = ("user", "swiped_user")

    def __str__(self):
        return f"{self.user.username} {self.action} {self.swiped_user.username}"
