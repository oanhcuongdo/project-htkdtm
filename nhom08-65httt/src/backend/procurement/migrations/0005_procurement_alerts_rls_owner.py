from pathlib import Path

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("procurement", "0004_procurement_reporting"),
    ]

    operations = [
        migrations.RunSQL(
            sql=Path(__file__).with_name("0005_procurement_alerts_rls_owner.sql").read_text(encoding="utf-8"),
            reverse_sql="""
                DROP VIEW IF EXISTS reporting.v_rls_identity;
                DROP TABLE IF EXISTS reporting.superset_user_mapping;
                DROP VIEW IF EXISTS reporting.v_procurement_alerts;
                CREATE VIEW reporting.v_procurement_alerts AS
                SELECT
                    event.id AS alert_id,
                    scenario.plan_id,
                    scenario.id AS snapshot_id,
                    scenario.revision AS snapshot_revision,
                    scenario.plan_version AS snapshot_plan_version,
                    event.rule_version,
                    event.alert_type,
                    event.priority,
                    event.status,
                    event.created_at AS alert_created_at,
                    event.updated_at AS alert_updated_at,
                    assignment.assignee_id
                FROM public.alerts_alertevent AS event
                JOIN public.procurement_scenariosnapshot AS scenario ON scenario.id = event.scenario_id
                LEFT JOIN public.alerts_alertassignment AS assignment ON assignment.alert_id = event.id
                WHERE event.alert_type = 'procurement_budget_exceeded';
                REVOKE ALL ON reporting.v_procurement_alerts FROM PUBLIC;
            """,
        ),
    ]
