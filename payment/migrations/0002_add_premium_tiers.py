from django.db import migrations


def create_premium_tiers(apps, schema_editor):
    PremiumTier = apps.get_model("payment", "PremiumTier")

    # Basic Premium Tier
    PremiumTier.objects.create(
        name="basic",
        display_name="Basic Premium",
        description="Start connecting with more students across campus",
        monthly_price=19.99,
        annual_price=199.99,
        features={
            "unlimited_swipes": True,
            "see_likes": True,
            "monthly_boosts": 1,
            "advanced_filters": False,
            "priority_matching": False,
            "read_receipts": False,
            "profile_themes": False,
            "incognito_mode": False,
        },
    )

    # Enhanced Matching Tier
    PremiumTier.objects.create(
        name="enhanced",
        display_name="Enhanced Matching",
        description="Get better matches and stand out from the crowd",
        monthly_price=29.99,
        annual_price=299.99,
        features={
            "unlimited_swipes": True,
            "see_likes": True,
            "monthly_boosts": 2,
            "advanced_filters": True,
            "priority_matching": True,
            "read_receipts": True,
            "profile_themes": False,
            "incognito_mode": False,
        },
    )

    # Premium Plus Tier
    PremiumTier.objects.create(
        name="premium_plus",
        display_name="Premium Plus",
        description="Get the ultimate campus dating experience",
        monthly_price=39.99,
        annual_price=399.99,
        features={
            "unlimited_swipes": True,
            "see_likes": True,
            "monthly_boosts": 4,
            "advanced_filters": True,
            "priority_matching": True,
            "read_receipts": True,
            "profile_themes": True,
            "incognito_mode": True,
        },
    )


def remove_premium_tiers(apps, schema_editor):
    PremiumTier = apps.get_model("payment", "PremiumTier")
    PremiumTier.objects.all().delete()


class Migration(migrations.Migration):
    dependencies = [
        ("payment", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(create_premium_tiers, remove_premium_tiers),
    ]
