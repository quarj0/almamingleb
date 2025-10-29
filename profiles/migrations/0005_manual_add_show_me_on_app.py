from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("profiles", "0004_merge_20251029_0935"),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
            ALTER TABLE accounts_userprofile
            ADD COLUMN show_me_on_app boolean DEFAULT true;
            """,
            reverse_sql="""
            ALTER TABLE accounts_userprofile
            DROP COLUMN show_me_on_app;
            """,
        ),
    ]
