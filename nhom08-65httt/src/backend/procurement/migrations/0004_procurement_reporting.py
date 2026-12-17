from pathlib import Path

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("procurement", "0003_purchaseplan_civicrm_organization"),
        ("alerts", "0002_preserve_alert_audit"),
    ]

    operations = [
        migrations.RunSQL(
            sql=Path(__file__).with_name("0004_procurement_reporting.sql").read_text(encoding="utf-8"),
            reverse_sql="""
                DROP VIEW reporting.v_procurement_alerts;
                DROP VIEW reporting.v_procurement_plan_summary;
            """,
        ),
    ]
