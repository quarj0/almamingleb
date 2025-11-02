from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("campus", "0001_initial"),
    ]

    operations = [
        migrations.AddField(
            model_name="safetycheckin",
            name="contact_name",
            field=models.CharField(blank=True, max_length=120),
        ),
        migrations.AddField(
            model_name="safetycheckin",
            name="contact_phone",
            field=models.CharField(blank=True, max_length=32),
        ),
    ]
