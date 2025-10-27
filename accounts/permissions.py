from rest_framework import permissions


class IsPremiumUser(permissions.BasePermission):
    """
    Custom permission to only allow premium users to access messaging.
    """

    message = "Messaging is only available to premium members. Upgrade to premium to start chatting!"

    def has_permission(self, request, view):
        return request.user.profile.is_premium
