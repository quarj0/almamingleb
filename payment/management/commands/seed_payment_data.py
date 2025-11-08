from decimal import Decimal

from django.core.management.base import BaseCommand

from payment.models import CoinPackage, PremiumTier


DEFAULT_TIERS = [
    {
        "name": "basic",
        "display_name": "Basic Premium",
        "description": "Start with premium essentials to boost your matches.",
        "monthly_price": Decimal("9.99"),
        "annual_price": Decimal("79.99"),
        "features": {
            "daily_swipe_cap": {"monthly": 50, "annual": 80},
            "super_likes": {"monthly": 1, "annual": 2},
            "monthly_boosts": {"monthly": 0, "annual": 1},
            "see_likes": True,
            "advanced_filters": False,
            "priority_matching": False,
            "read_receipts": False,
            "profile_themes": True,
            "incognito_mode": False,
            "unlimited_swipes": {"monthly": False, "annual": False},
        },
    },
    {
        "name": "enhanced",
        "display_name": "Enhanced Matching",
        "description": "Advanced filters and smarter matches.",
        "monthly_price": Decimal("19.99"),
        "annual_price": Decimal("149.99"),
        "features": {
            "daily_swipe_cap": {"monthly": 120, "annual": None},
            "super_likes": {"monthly": 3, "annual": 5},
            "monthly_boosts": {"monthly": 1, "annual": 2},
            "see_likes": True,
            "advanced_filters": True,
            "priority_matching": True,
            "read_receipts": True,
            "profile_themes": True,
            "incognito_mode": False,
            "unlimited_swipes": {"monthly": False, "annual": True},
        },
    },
    {
        "name": "premium_plus",
        "display_name": "Premium Plus",
        "description": "All features unlocked, priority everywhere.",
        "monthly_price": Decimal("29.99"),
        "annual_price": Decimal("239.99"),
        "features": {
            "daily_swipe_cap": {"monthly": None, "annual": None},
            "super_likes": {"monthly": 5, "annual": 10},
            "monthly_boosts": {"monthly": 2, "annual": 6},
            "see_likes": True,
            "advanced_filters": True,
            "priority_matching": True,
            "read_receipts": True,
            "profile_themes": True,
            "incognito_mode": True,
            "unlimited_swipes": {"monthly": True, "annual": True},
        },
    },
]


DEFAULT_COIN_PACKAGES = [
    {
        "name": "Starter",
        "coins": 100,
        "bonus_coins": 0,
        "price": Decimal("10.00"),
        "sort_order": 1,
    },
    {
        "name": "Value",
        "coins": 250,
        "bonus_coins": 25,
        "price": Decimal("20.00"),
        "sort_order": 2,
    },
    {
        "name": "Popular",
        "coins": 600,
        "bonus_coins": 100,
        "price": Decimal("45.00"),
        "sort_order": 3,
    },
    {
        "name": "Mega",
        "coins": 1500,
        "bonus_coins": 300,
        "price": Decimal("100.00"),
        "sort_order": 4,
    },
]


class Command(BaseCommand):
    help = "Seed default Premium tiers and Coin packages if none exist"

    def handle(self, *args, **options):
        created_tiers = 0
        for tier in DEFAULT_TIERS:
            obj, created = PremiumTier.objects.get_or_create(
                name=tier["name"],
                defaults={
                    "display_name": tier["display_name"],
                    "description": tier["description"],
                    "monthly_price": tier["monthly_price"],
                    "annual_price": tier["annual_price"],
                    "features": tier["features"],
                    "is_active": True,
                },
            )
            if created:
                created_tiers += 1

        created_packages = 0
        for pkg in DEFAULT_COIN_PACKAGES:
            obj, created = CoinPackage.objects.get_or_create(
                name=pkg["name"],
                defaults={
                    "coins": pkg["coins"],
                    "bonus_coins": pkg["bonus_coins"],
                    "price": pkg["price"],
                    "sort_order": pkg["sort_order"],
                    "is_active": True,
                },
            )
            if created:
                created_packages += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Seed complete. Premium tiers created: {created_tiers}, coin packages created: {created_packages}."
            )
        )
