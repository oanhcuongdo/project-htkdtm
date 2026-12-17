from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("market", "0008_newsarticle_article_highlights")]

    operations = [
        migrations.AddField(
            model_name="newsarticle",
            name="highlights_checked_hash",
            field=models.CharField(blank=True, max_length=64),
        ),
    ]
