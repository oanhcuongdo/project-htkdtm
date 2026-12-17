import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("crm_integration", "0001_initial"),
        ("procurement", "0002_snapshot_immutable"),
    ]

    operations = [
        migrations.AddField(
            model_name="purchaseplan",
            name="civicrm_organization",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="purchase_plans",
                to="crm_integration.civicrmorganization",
            ),
        ),
    ]
