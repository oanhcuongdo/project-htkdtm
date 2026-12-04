import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("market", "0002_exchange_rate_observation"),
    ]

    operations = [
        migrations.CreateModel(
            name="NewsArticle",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("original_url", models.URLField(max_length=500)),
                ("title", models.CharField(max_length=500)),
                ("published_at", models.DateTimeField(blank=True, null=True)),
                ("collected_at", models.DateTimeField()),
                ("content_hash", models.CharField(max_length=64)),
                ("quality_status", models.CharField(choices=[("valid", "Đủ metadata"), ("partial", "Thiếu metadata tùy chọn")], max_length=12)),
                ("topic", models.CharField(blank=True, max_length=100)),
                ("content_excerpt", models.TextField(blank=True)),
                ("source", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="news_articles", to="market.source")),
            ],
            options={
                "db_table": "news_article",
                "indexes": [
                    models.Index(fields=["-published_at"], name="news_published_at_idx"),
                    models.Index(fields=["source", "topic"], name="news_source_topic_idx"),
                ],
                "constraints": [
                    models.UniqueConstraint(fields=("source", "original_url"), name="news_source_url_identity"),
                ],
            },
        ),
    ]
