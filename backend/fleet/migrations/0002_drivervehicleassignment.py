import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("fleet", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="DriverVehicleAssignment",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("started_at", models.DateTimeField()),
                ("ended_at", models.DateTimeField(blank=True, null=True)),
                ("assignment_source", models.CharField(default="DRIVER_SELECTED", max_length=24)),
                ("recorded_at", models.DateTimeField(auto_now_add=True)),
                ("combination", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="driver_assignments", to="fleet.vehiclecombination")),
                ("driver", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="vehicle_assignments", to=settings.AUTH_USER_MODEL)),
                ("snapshot", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="driver_assignments", to="fleet.vehicleconfigurationsnapshot")),
            ],
            options={
                "ordering": ("driver_id", "-started_at"),
                "indexes": [
                    models.Index(fields=["driver", "started_at"], name="fleet_assign_user_start_idx"),
                    models.Index(fields=["combination", "started_at"], name="fleet_assign_combo_start_idx"),
                ],
                "constraints": [
                    models.UniqueConstraint(condition=models.Q(("ended_at__isnull", True)), fields=("driver",), name="fleet_driver_one_active_assignment_uniq"),
                    models.CheckConstraint(condition=models.Q(("ended_at__isnull", True), ("ended_at__gt", models.F("started_at")), _connector="OR"), name="fleet_driver_assignment_period_chk"),
                ],
            },
        ),
    ]
