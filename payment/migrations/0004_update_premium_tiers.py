from decimal import Decimal

from django.db import migrations


def update_premium_tiers(apps, schema_editor):
    PremiumTier = apps.get_model("payment", "PremiumTier")

    tier_updates = {
        "basic": {
            "monthly_price": Decimal("20.00"),
            "annual_price": Decimal("200.00"),
            "features": {
                "see_likes": True,
                "advanced_filters": False,
                "priority_matching": False,
                "read_receipts": False,
                "profile_themes": False,
                "incognito_mode": False,
                "monthly_boosts": {"monthly": 1, "annual": 2},
                "daily_swipe_cap": {"monthly": 10, "annual": 20},
                "super_likes": {"monthly": 10, "annual": 20},
                "unlimited_swipes": {"monthly": False, "annual": False},
            },
        },
        "enhanced": {
            "monthly_price": Decimal("30.00"),
            "annual_price": Decimal("300.00"),
            "features": {
                "see_likes": True,
                "advanced_filters": True,
                "priority_matching": True,
                "read_receipts": True,
                "profile_themes": False,
                "incognito_mode": False,
                "monthly_boosts": {"monthly": 2, "annual": 4},
                "daily_swipe_cap": {"monthly": 20, "annual": 180},
                "super_likes": {"monthly": 25, "annual": 35},
                "unlimited_swipes": {"monthly": False, "annual": False},
            },
        },
        "premium_plus": {
            "monthly_price": Decimal("40.00"),
            "annual_price": Decimal("400.00"),
            "features": {
                "see_likes": True,
                "advanced_filters": True,
                "priority_matching": True,
                "read_receipts": True,
                "profile_themes": True,
                "incognito_mode": True,
                "monthly_boosts": {"monthly": 4, "annual": 6},
                "daily_swipe_cap": {"monthly": 30, "annual": None},
                "super_likes": {"monthly": 35, "annual": 50},
                "unlimited_swipes": {"monthly": False, "annual": True},
            },
        },
    }

    for tier_name, data in tier_updates.items():
        try:
            tier = PremiumTier.objects.get(name=tier_name)
        except PremiumTier.DoesNotExist:
            continue

        tier.monthly_price = data["monthly_price"]
        tier.annual_price = data["annual_price"]
        tier.features = data["features"]
        tier.save(update_fields=["monthly_price", "annual_price", "features"])


def revert_premium_tiers(apps, schema_editor):
    PremiumTier = apps.get_model("payment", "PremiumTier")

    legacy_data = {
        "basic": {
            "monthly_price": Decimal("19.99"),
            "annual_price": Decimal("199.99"),
            "features": {
                "unlimited_swipes": True,
                "see_likes": True,
                "monthly_boosts": 1,
                "advanced_filters": False,
                "priority_matching": False,
                "read_receipts": False,
                "profile_themes": False,
                "incognito_mode": False,
            },
        },
        "enhanced": {
            "monthly_price": Decimal("29.99"),
            "annual_price": Decimal("299.99"),
            "features": {
                "unlimited_swipes": True,
                "see_likes": True,
                "monthly_boosts": 2,
                "advanced_filters": True,
                "priority_matching": True,
                "read_receipts": True,
                "profile_themes": False,
                "incognito_mode": False,
            },
        },
        "premium_plus": {
            "monthly_price": Decimal("39.99"),
            "annual_price": Decimal("399.99"),
            "features": {
                "unlimited_swipes": True,
                "see_likes": True,
                "monthly_boosts": 4,
                "advanced_filters": True,
                "priority_matching": True,
                "read_receipts": True,
                "profile_themes": True,
                "incognito_mode": True,
            },
        },
    }

    for tier_name, data in legacy_data.items():
        try:
            tier = PremiumTier.objects.get(name=tier_name)
        except PremiumTier.DoesNotExist:
            continue

        tier.monthly_price = data["monthly_price"]
        tier.annual_price = data["annual_price"]
        tier.features = data["features"]
        tier.save(update_fields=["monthly_price", "annual_price", "features"])


class Migration(migrations.Migration):
    dependencies = [
        ("payment", "0003_alter_payment_payment_method"),
    ]

    operations = [
        migrations.RunPython(update_premium_tiers, revert_premium_tiers),
    ]
