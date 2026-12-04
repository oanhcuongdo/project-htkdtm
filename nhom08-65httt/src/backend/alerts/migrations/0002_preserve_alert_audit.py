from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("alerts", "0001_initial")]

    operations = [
        migrations.RunSQL(
            sql="""
                CREATE FUNCTION alerts_reject_audit_mutation() RETURNS trigger
                LANGUAGE plpgsql AS $$
                BEGIN
                    RAISE EXCEPTION 'Alert evidence and action history are immutable'
                        USING ERRCODE = '23514';
                END;
                $$;

                CREATE TRIGGER alert_event_preserve_evidence
                BEFORE UPDATE OF rule_id, rule_version, alert_type, priority, reason, evidence,
                                 dedup_key, scenario_id, created_at OR DELETE ON alerts_alertevent
                FOR EACH ROW EXECUTE FUNCTION alerts_reject_audit_mutation();

                CREATE TRIGGER alert_action_append_only
                BEFORE UPDATE OR DELETE ON alerts_alertactionlog
                FOR EACH ROW EXECUTE FUNCTION alerts_reject_audit_mutation();
            """,
            reverse_sql="""
                DROP TRIGGER alert_action_append_only ON alerts_alertactionlog;
                DROP TRIGGER alert_event_preserve_evidence ON alerts_alertevent;
                DROP FUNCTION alerts_reject_audit_mutation();
            """,
        ),
    ]
