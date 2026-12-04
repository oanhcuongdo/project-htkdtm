from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("market", "0004_news_analysis")]

    operations = [
        migrations.CreateModel(
            name="MarketBrief",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("period", models.CharField(choices=[("daily", "Theo ngày"), ("weekly", "Theo tuần")], max_length=6)),
                ("period_start", models.DateField()),
                ("period_end", models.DateField()),
                ("as_of", models.DateTimeField()),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("snapshot_hash", models.CharField(max_length=64, unique=True)),
                ("snapshot", models.JSONField()),
                ("approval_status", models.CharField(default="draft", max_length=12)),
            ],
            options={
                "db_table": "market_brief",
                "indexes": [models.Index(fields=["period", "-period_start"], name="market_brief_period_idx")],
                "constraints": [
                    models.CheckConstraint(condition=models.Q(period__in=["daily", "weekly"]),
                                           name="market_brief_valid_period"),
                    models.CheckConstraint(condition=models.Q(period_end__gte=models.F("period_start")),
                                           name="market_brief_dates"),
                ],
            },
        ),
        migrations.RunSQL(
            sql="""
                CREATE FUNCTION market_brief_reject_changes() RETURNS trigger
                LANGUAGE plpgsql AS $$
                BEGIN
                    RAISE EXCEPTION 'Market brief snapshots are immutable' USING ERRCODE = '23514';
                END;
                $$;
                CREATE TRIGGER market_brief_immutable
                BEFORE UPDATE OR DELETE ON market_brief
                FOR EACH ROW EXECUTE FUNCTION market_brief_reject_changes();
            """,
            reverse_sql="""
                DROP TRIGGER market_brief_immutable ON market_brief;
                DROP FUNCTION market_brief_reject_changes();
            """,
        ),
    ]
