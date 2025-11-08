from django.contrib import admin
from .models import ProfileVerificationRequest


@admin.register(ProfileVerificationRequest)
class ProfileVerificationRequestAdmin(admin.ModelAdmin):
    list_display = ("user", "status", "created_at", "updated_at")
    search_fields = ("user__username", "status")
    list_filter = ("status", "created_at")
