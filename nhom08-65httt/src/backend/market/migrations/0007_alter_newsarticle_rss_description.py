from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("market", "0006_newsarticle_rss_description"),
    ]

    operations = [
        migrations.AlterField(
            model_name="newsarticle",
            name="rss_description",
            field=models.CharField(blank=True, max_length=1200),
        ),
    ]
