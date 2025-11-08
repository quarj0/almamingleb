from django.contrib import admin
from django.db import transaction

from common.services import PaymentService
from common.utils import CacheManager
from .models import (
    CoinPackage,
    CoinTransaction,
    Payment,
    PremiumSubscription,
    PremiumTier,
    handle_coin_purchase,
)


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "payment_type",
        "amount",
        "status",
        "paystack_reference",
        "created_at",
    )
    list_filter = ("payment_type", "status")
    search_fields = ("user__username", "user__email", "paystack_reference")
    actions = ["reconcile_with_paystack"]

    @admin.action(
        description="Reconcile selected coin purchases with Paystack and credit coins"
    )
    def reconcile_with_paystack(self, request, queryset):
        success = fail = 0
        for payment in queryset.filter(payment_type="coin_purchase"):
            ref = payment.paystack_reference
            if not ref:
                fail += 1
                continue
            try:
                verification = PaymentService.verify_payment(ref)
                if (verification or {}).get("status") != "success":
                    fail += 1
                    continue
                with transaction.atomic():
                    payment.status = "completed"
                    payment.provider_response = verification
                    payment.save(update_fields=["status", "provider_response"])
                    if not CoinTransaction.objects.filter(payment=payment).exists():
                        handle_coin_purchase(payment)
                        CacheManager.invalidate_cache("profile:stats", payment.user_id)
                success += 1
            except Exception:
                fail += 1
        self.message_user(request, f"Reconciled: {success}, failed/skipped: {fail}")


@admin.register(PremiumTier)
class PremiumTierAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "monthly_price", "annual_price", "created_at")
    search_fields = ("name",)
    ordering = ("name",)
    fieldsets = (
        (
            None,
            {
                "fields": (
                    "name",
                    "description",
                    "features",
                    "monthly_price",
                    "annual_price",
                )
            },
        ),
        (
            "Paystack Integration",
            {
                "classes": ("collapse",),
                "fields": ("paystack_monthly_plan", "paystack_annual_plan"),
            },
        ),
    )


@admin.register(PremiumSubscription)
class PremiumSubscriptionAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "tier", "status", "billing_cycle", "end_date")
    list_filter = ("status", "billing_cycle")
    search_fields = ("user__username", "user__email")


@admin.register(CoinPackage)
class CoinPackageAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "coins", "bonus_coins", "price", "sort_order")
    search_fields = ("name",)
    ordering = ("sort_order",)


@admin.register(CoinTransaction)
class CoinTransactionAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "transaction_type", "coins", "payment", "created_at")
    list_filter = ("transaction_type",)
    search_fields = ("user__username", "user__email")
