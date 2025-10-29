from django.db import migrations


def create_default_themes(apps, schema_editor):
    ProfileTheme = apps.get_model("profiles", "ProfileTheme")

    themes = [
        {
            "name": "classic",
            "display_name": "Classic",
            "description": "Clean and professional look with modern accents",
            "primary_color": "#4B0082",  # Indigo
            "secondary_color": "#FFFFFF",  # White
            "accent_color": "#FF1493",  # Deep Pink
            "background_color": "#F8F9FA",  # Light Gray
            "text_color": "#212529",  # Dark Gray
            "premium_only": False,
        },
        {
            "name": "midnight",
            "display_name": "Midnight Dreams",
            "description": "Dark and mysterious with a touch of elegance",
            "primary_color": "#191970",  # Midnight Blue
            "secondary_color": "#2C2C54",  # Dark Purple
            "accent_color": "#9B59B6",  # Amethyst
            "background_color": "#121212",  # Near Black
            "text_color": "#E0E0E0",  # Light Gray
            "gradient_start": "#191970",
            "gradient_end": "#4B0082",
            "premium_only": True,
        },
        {
            "name": "sunset",
            "display_name": "Sunset Vibes",
            "description": "Warm and inviting with gradient effects",
            "primary_color": "#FF8C00",  # Dark Orange
            "secondary_color": "#FFD700",  # Gold
            "accent_color": "#FF4500",  # Orange Red
            "background_color": "#FFF5E6",  # Light Peach
            "text_color": "#333333",  # Dark Gray
            "gradient_start": "#FF8C00",
            "gradient_end": "#FF4500",
            "premium_only": True,
        },
        {
            "name": "ocean",
            "display_name": "Ocean Breeze",
            "description": "Cool and calming blues with a modern twist",
            "primary_color": "#006994",  # Ocean Blue
            "secondary_color": "#E0FFFF",  # Light Cyan
            "accent_color": "#20B2AA",  # Light Sea Green
            "background_color": "#F0FFFF",  # Azure
            "text_color": "#333333",  # Dark Gray
            "gradient_start": "#006994",
            "gradient_end": "#20B2AA",
            "premium_only": True,
        },
    ]

    for theme_data in themes:
        ProfileTheme.objects.create(**theme_data)


def remove_default_themes(apps, schema_editor):
    ProfileTheme = apps.get_model("profiles", "ProfileTheme")
    ProfileTheme.objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [
        ("profiles", "0002_profiletheme_usertheme"),
    ]

    operations = [
        migrations.RunPython(create_default_themes, remove_default_themes),
    ]
