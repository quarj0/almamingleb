from rest_framework import serializers
from .models import ProfileTheme, UserTheme


class ProfileThemeSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProfileTheme
        fields = [
            "id",
            "name",
            "display_name",
            "description",
            "primary_color",
            "secondary_color",
            "accent_color",
            "background_color",
            "text_color",
            "gradient_start",
            "gradient_end",
            "background_pattern",
            "premium_only",
        ]


class UserThemeSerializer(serializers.ModelSerializer):
    theme = ProfileThemeSerializer(read_only=True)
    theme_id = serializers.IntegerField(write_only=True)
    custom_colors = serializers.SerializerMethodField()

    class Meta:
        model = UserTheme
        fields = [
            "theme",
            "theme_id",
            "custom_primary_color",
            "custom_accent_color",
            "custom_colors",
        ]

    def get_custom_colors(self, obj):
        return obj.get_theme_colors()

    def validate_theme_id(self, value):
        try:
            theme = ProfileTheme.objects.get(id=value)
            if (
                theme.premium_only
                and not self.context["request"].user.premium_subscription.is_active
            ):
                raise serializers.ValidationError(
                    "This theme requires an active premium subscription"
                )
            return value
        except ProfileTheme.DoesNotExist:
            raise serializers.ValidationError("Invalid theme selected")
