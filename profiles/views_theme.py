from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from .models import ProfileTheme, UserTheme
from .serializers_theme import ProfileThemeSerializer, UserThemeSerializer
from common.premium import PremiumFeatures


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def list_themes(request):
    """List available themes"""
    # Check if user is premium
    is_premium = (
        hasattr(request.user, "premium_subscription")
        and request.user.premium_subscription.is_active
    )

    # Get themes based on premium status
    if is_premium:
        themes = ProfileTheme.objects.filter(is_active=True)
    else:
        themes = ProfileTheme.objects.filter(is_active=True, premium_only=False)

    serializer = ProfileThemeSerializer(themes, many=True)
    return Response(serializer.data)


@api_view(["GET", "PUT"])
@permission_classes([IsAuthenticated])
def user_theme(request):
    """Get or update user's theme"""
    # Get or create user's theme
    theme, created = UserTheme.objects.get_or_create(
        user=request.user,
        defaults={"theme": ProfileTheme.objects.filter(name="classic").first()},
    )

    if request.method == "GET":
        serializer = UserThemeSerializer(theme)
        return Response(serializer.data)

    # Update theme
    serializer = UserThemeSerializer(
        theme, data=request.data, context={"request": request}
    )

    if serializer.is_valid():
        # Check if user can use custom colors (premium feature)
        if any(
            [
                request.data.get("custom_primary_color"),
                request.data.get("custom_accent_color"),
            ]
        ):
            if not PremiumFeatures.has_profile_themes(request.user):
                return Response(
                    {"error": "Custom colors require a premium subscription"},
                    status=status.HTTP_403_FORBIDDEN,
                )

        serializer.save()
        return Response(serializer.data)

    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
