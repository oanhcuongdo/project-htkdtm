from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("procurement", "0001_initial")]

    operations = [
        migrations.RunSQL(
            sql="""
                CREATE FUNCTION procurement_reject_snapshot_mutation() RETURNS trigger
                LANGUAGE plpgsql AS $$
                BEGIN
                    RAISE EXCEPTION 'Procurement snapshots are immutable' USING ERRCODE = '23514';
                END;
                $$;

                CREATE TRIGGER procurement_snapshot_immutable
                BEFORE UPDATE OR DELETE ON procurement_scenariosnapshot
                FOR EACH ROW EXECUTE FUNCTION procurement_reject_snapshot_mutation();
            """,
            reverse_sql="""
                DROP TRIGGER procurement_snapshot_immutable ON procurement_scenariosnapshot;
                DROP FUNCTION procurement_reject_snapshot_mutation();
            """,
        ),
    ]
