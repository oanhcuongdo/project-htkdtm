from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("market", "0005_market_brief"),
    ]

    operations = [
        migrations.AddField(
            model_name="newsarticle",
            name="rss_description",
            field=models.CharField(blank=True, max_length=220),
        ),
    ]
