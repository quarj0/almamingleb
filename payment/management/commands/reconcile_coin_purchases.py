from django.core.management.base import BaseCommand
from django.db import transaction

from common.services import PaymentService
from common.utils import CacheManager
from payment.models import CoinTransaction, Payment, handle_coin_purchase


class Command(BaseCommand):
    help = "Verify pending coin purchases with provider and credit coins if successful."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Do not persist changes; only report what would happen.",
        )
        parser.add_argument(
            "--include-completed",
            action="store_true",
            help="Also scan completed payments without a CoinTransaction and reconcile them.",
        )
        parser.add_argument(
            "--reference",
            dest="reference",
            help="Reconcile a specific Paystack reference only.",
        )

    def handle(self, *args, **options):
        dry_run = options.get("dry_run", False)
        include_completed = options.get("include_completed", False)

        ref = options.get("reference")
        if ref:
            qs = Payment.objects.filter(paystack_reference=ref)
        else:
            qs = Payment.objects.filter(payment_type="coin_purchase").exclude(
                status="completed"
            )
            if include_completed:
                extra = Payment.objects.filter(
                    payment_type="coin_purchase", status="completed"
                ).exclude(
                    id__in=CoinTransaction.objects.filter(
                        payment__isnull=False
                    ).values_list("payment_id", flat=True)
                )
                qs = qs.union(extra)

        total = credited = failed = 0

        for payment in qs.order_by("-created_at"):
            total += 1
            ref = payment.paystack_reference
            if not ref:
                self.stdout.write(
                    self.style.WARNING(
                        f"Skipping payment #{payment.id}: missing reference"
                    )
                )
                failed += 1
                continue

            self.stdout.write(f"Verifying {ref} for user {payment.user_id}…")
            try:
                verification = PaymentService.verify_payment(ref)
                if (verification or {}).get("status") != "success":
                    self.stdout.write(
                        self.style.WARNING(f"Reference {ref} not completed yet")
                    )
                    continue

                if dry_run:
                    self.stdout.write(
                        self.style.SUCCESS(f"[DRY-RUN] Would credit coins for {ref}")
                    )
                    credited += 1
                    continue

                with transaction.atomic():
                    payment.status = "completed"
                    payment.provider_response = verification
                    payment.save(update_fields=["status", "provider_response"])

                    # Only credit if no CoinTransaction exists with this payment
                    exists = CoinTransaction.objects.filter(payment=payment).exists()
                    if not exists:
                        handle_coin_purchase(payment)
                        CacheManager.invalidate_cache("profile:stats", payment.user_id)
                        self.stdout.write(
                            self.style.SUCCESS(f"Credited coins for {ref}")
                        )
                        credited += 1
                    else:
                        self.stdout.write(
                            self.style.WARNING(f"Coins already credited for {ref}")
                        )

            except Exception as exc:
                self.stdout.write(self.style.ERROR(f"Failed {ref}: {exc}"))
                failed += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"Reconcile complete. scanned={total} credited={credited} failed={failed}"
            )
        )
