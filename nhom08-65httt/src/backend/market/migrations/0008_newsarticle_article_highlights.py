from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("market", "0007_alter_newsarticle_rss_description"),
    ]

    operations = [
        migrations.AddField(
            model_name="newsarticle",
            name="article_highlights",
            field=models.TextField(blank=True),
        ),
    ]
