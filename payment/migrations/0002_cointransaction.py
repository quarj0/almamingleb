from django.db import migrations, models
import django.db.models.deletion
from django.conf import settings


class Migration(migrations.Migration):

    dependencies = [
        ("payment", "0001_initial"),
    ]

    operations = [
        migrations.CreateModel(
            name="CoinTransaction",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                (
                    "transaction_type",
                    models.CharField(
                        choices=[
                            ("purchase", "Coin Purchase"),
                            ("spend", "Coin Spent"),
                            ("bonus", "Bonus Coins"),
                        ],
                        max_length=10,
                    ),
                ),
                ("coins", models.IntegerField()),
                ("description", models.CharField(blank=True, max_length=255)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "payment",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="coin_transactions",
                        to="payment.payment",
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="coin_transactions",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={
                "ordering": ["-created_at"],
            },
        ),
        migrations.AddIndex(
            model_name="cointransaction",
            index=models.Index(
                fields=["user", "created_at"], name="payment_co_user_id_12f9e3_idx"
            ),
        ),
        migrations.AddIndex(
            model_name="cointransaction",
            index=models.Index(
                fields=["transaction_type", "created_at"],
                name="payment_co_transac_7f0a9a_idx",
            ),
        ),
    ]
