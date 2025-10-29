from rest_framework import permissions


class IsPremiumUser(permissions.BasePermission):
    """Allow access only to users with an active premium profile."""

    message = (
        "Messaging is only available to premium members. Upgrade to premium to start chatting!"
    )

    def has_permission(self, request, view):
        user = getattr(request, "user", None)
        if user is None or not user.is_authenticated:
            return False
        return getattr(user.profile, "is_premium", False)
