from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("market", "0009_newsarticle_highlights_checked_hash")]

    operations = [
        migrations.AddField(
            model_name="newsarticle", name="excerpt_permission_ref",
            field=models.CharField(blank=True, max_length=200),
        ),
        migrations.AddField(
            model_name="newsarticle", name="excerpt_permission_digest",
            field=models.CharField(blank=True, max_length=64),
        ),
        migrations.AddField(
            model_name="newsarticle", name="excerpt_permission_revoked",
            field=models.BooleanField(default=False),
        ),
    ]
