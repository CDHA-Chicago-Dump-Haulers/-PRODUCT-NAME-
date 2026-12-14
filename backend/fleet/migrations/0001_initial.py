# Generated for the fleet domain foundation.
import uuid

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        ("accounts", "0002_company_driverprofile_driverrolehistory_and_more"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Vehicle",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("category", models.CharField(choices=[("STRAIGHT_TRUCK", "Straight truck"), ("TRACTOR", "Tractor"), ("OTHER_POWERED", "Other powered vehicle")], max_length=24)),
                ("manufacturer", models.CharField(blank=True, max_length=100)),
                ("model_name", models.CharField(blank=True, max_length=100)),
                ("model_year", models.PositiveSmallIntegerField(blank=True, null=True)),
                ("vin", models.CharField(blank=True, max_length=32)),
                ("unit_number", models.CharField(blank=True, max_length=40)),
                ("plate_number", models.CharField(blank=True, max_length=24)),
                ("plate_jurisdiction", models.CharField(blank=True, max_length=80)),
                ("status", models.CharField(choices=[("ACTIVE", "Active"), ("INACTIVE", "Inactive"), ("RETIRED", "Retired")], default="ACTIVE", max_length=12)),
                ("length_mm", models.PositiveIntegerField(blank=True, null=True)),
                ("width_mm", models.PositiveIntegerField(blank=True, null=True)),
                ("height_mm", models.PositiveIntegerField(blank=True, null=True)),
                ("empty_weight_kg", models.PositiveIntegerField(blank=True, null=True)),
                ("manufacturer_gvwr_kg", models.PositiveIntegerField(blank=True, null=True)),
                ("registered_gross_weight_kg", models.PositiveIntegerField(blank=True, null=True)),
                ("operational_gross_limit_kg", models.PositiveIntegerField(blank=True, null=True)),
                ("payload_capacity_kg", models.PositiveIntegerField(blank=True, null=True)),
                ("fuel_tank_capacity_l", models.DecimalField(blank=True, decimal_places=2, max_digits=9, null=True)),
                ("average_fuel_economy_mpg_us", models.DecimalField(blank=True, decimal_places=3, max_digits=7, null=True)),
                ("fuel_economy_source", models.CharField(blank=True, max_length=24)),
                ("notes", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("owner_company", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="owned_vehicles", to="accounts.company")),
                ("owner_user", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="owned_vehicles", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "ordering": ("unit_number", "id"),
                "indexes": [
                    models.Index(fields=["owner_user", "status"], name="fleet_vehicle_user_status_idx"),
                    models.Index(fields=["owner_company", "status"], name="fleet_vehicle_co_status_idx"),
                ],
                "constraints": [
                    models.CheckConstraint(condition=models.Q(models.Q(("owner_company__isnull", True), ("owner_user__isnull", False)), models.Q(("owner_company__isnull", False), ("owner_user__isnull", True)), _connector="OR"), name="fleet_vehicle_one_owner_chk"),
                    models.UniqueConstraint(condition=models.Q(("vin", ""), _negated=True), fields=("vin",), name="fleet_vehicle_vin_uniq"),
                    models.CheckConstraint(condition=models.Q(("model_year__isnull", True), models.Q(("model_year__gte", 1900), ("model_year__lte", 2100)), _connector="OR"), name="fleet_vehicle_year_chk"),
                ],
            },
        ),
        migrations.CreateModel(
            name="Trailer",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("category", models.CharField(choices=[("DUMP", "Dump"), ("FLATBED", "Flatbed"), ("LOWBOY", "Lowboy"), ("TANK", "Tank"), ("OTHER", "Other")], default="OTHER", max_length=16)),
                ("manufacturer", models.CharField(blank=True, max_length=100)),
                ("model_name", models.CharField(blank=True, max_length=100)),
                ("model_year", models.PositiveSmallIntegerField(blank=True, null=True)),
                ("vin", models.CharField(blank=True, max_length=32)),
                ("unit_number", models.CharField(blank=True, max_length=40)),
                ("plate_number", models.CharField(blank=True, max_length=24)),
                ("plate_jurisdiction", models.CharField(blank=True, max_length=80)),
                ("status", models.CharField(choices=[("ACTIVE", "Active"), ("INACTIVE", "Inactive"), ("RETIRED", "Retired")], default="ACTIVE", max_length=12)),
                ("length_mm", models.PositiveIntegerField(blank=True, null=True)),
                ("width_mm", models.PositiveIntegerField(blank=True, null=True)),
                ("height_mm", models.PositiveIntegerField(blank=True, null=True)),
                ("empty_weight_kg", models.PositiveIntegerField(blank=True, null=True)),
                ("manufacturer_gvwr_kg", models.PositiveIntegerField(blank=True, null=True)),
                ("registered_gross_weight_kg", models.PositiveIntegerField(blank=True, null=True)),
                ("operational_gross_limit_kg", models.PositiveIntegerField(blank=True, null=True)),
                ("payload_capacity_kg", models.PositiveIntegerField(blank=True, null=True)),
                ("notes", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("owner_company", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="owned_trailers", to="accounts.company")),
                ("owner_user", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="owned_trailers", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "ordering": ("unit_number", "id"),
                "indexes": [
                    models.Index(fields=["owner_user", "status"], name="fleet_trailer_user_status_idx"),
                    models.Index(fields=["owner_company", "status"], name="fleet_trailer_co_status_idx"),
                ],
                "constraints": [
                    models.CheckConstraint(condition=models.Q(models.Q(("owner_company__isnull", True), ("owner_user__isnull", False)), models.Q(("owner_company__isnull", False), ("owner_user__isnull", True)), _connector="OR"), name="fleet_trailer_one_owner_chk"),
                    models.UniqueConstraint(condition=models.Q(("vin", ""), _negated=True), fields=("vin",), name="fleet_trailer_vin_uniq"),
                ],
            },
        ),
        migrations.CreateModel(
            name="VehicleCombination",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("name", models.CharField(max_length=100)),
                ("status", models.CharField(choices=[("ACTIVE", "Active"), ("INACTIVE", "Inactive"), ("RETIRED", "Retired")], default="ACTIVE", max_length=12)),
                ("is_default", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("vehicle", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="combinations", to="fleet.vehicle")),
            ],
            options={
                "ordering": ("vehicle_id", "name", "id"),
                "indexes": [models.Index(fields=["vehicle", "status"], name="fleet_combo_vehicle_status_idx")],
                "constraints": [models.UniqueConstraint(condition=models.Q(("is_default", True)), fields=("vehicle",), name="fleet_combo_default_uniq")],
            },
        ),
        migrations.CreateModel(
            name="AxleAssembly",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("group_kind", models.CharField(choices=[("SINGLE", "Single axle group"), ("TANDEM", "Tandem"), ("TRIDEM", "Tridem"), ("OTHER", "Other")], max_length=8)),
                ("position_sequence", models.PositiveSmallIntegerField()),
                ("axle_count", models.PositiveSmallIntegerField()),
                ("rated_capacity_kg", models.PositiveIntegerField(blank=True, null=True)),
                ("group_spacing_mm", models.PositiveIntegerField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("trailer", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="axle_assemblies", to="fleet.trailer")),
                ("vehicle", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="axle_assemblies", to="fleet.vehicle")),
            ],
            options={
                "ordering": ("position_sequence", "id"),
                "indexes": [
                    models.Index(fields=["vehicle", "position_sequence"], name="fleet_axle_vehicle_pos_idx"),
                    models.Index(fields=["trailer", "position_sequence"], name="fleet_axle_trailer_pos_idx"),
                ],
                "constraints": [
                    models.CheckConstraint(condition=models.Q(models.Q(("trailer__isnull", True), ("vehicle__isnull", False)), models.Q(("trailer__isnull", False), ("vehicle__isnull", True)), _connector="OR"), name="fleet_axle_one_parent_chk"),
                    models.UniqueConstraint(condition=models.Q(("vehicle__isnull", False)), fields=("vehicle", "position_sequence"), name="fleet_axle_vehicle_seq_uniq"),
                    models.UniqueConstraint(condition=models.Q(("trailer__isnull", False)), fields=("trailer", "position_sequence"), name="fleet_axle_trailer_seq_uniq"),
                    models.CheckConstraint(condition=models.Q(("axle_count__gte", 1)), name="fleet_axle_count_positive_chk"),
                    models.CheckConstraint(condition=models.Q(("position_sequence__gte", 1)), name="fleet_axle_group_pos_chk"),
                ],
            },
        ),
        migrations.CreateModel(
            name="AxlePosition",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("sequence_number", models.PositiveSmallIntegerField()),
                ("axle_kind", models.CharField(choices=[("STEER", "Steer"), ("DRIVE", "Drive"), ("LIFT", "Lift"), ("OTHER", "Other")], default="OTHER", max_length=8)),
                ("steerable", models.BooleanField(default=False)),
                ("driven", models.BooleanField(default=False)),
                ("liftable", models.BooleanField(default=False)),
                ("tire_count", models.PositiveSmallIntegerField(blank=True, null=True)),
                ("spacing_from_previous_mm", models.PositiveIntegerField(blank=True, null=True)),
                ("assembly", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="axles", to="fleet.axleassembly")),
            ],
            options={
                "ordering": ("assembly_id", "sequence_number"),
                "constraints": [
                    models.UniqueConstraint(fields=("assembly", "sequence_number"), name="fleet_axle_pos_seq_uniq"),
                    models.CheckConstraint(condition=models.Q(("sequence_number__gte", 1)), name="fleet_axle_pos_seq_positive_chk"),
                ],
            },
        ),
        migrations.CreateModel(
            name="VehicleAccessGrant",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("authorization_type", models.CharField(max_length=24)),
                ("can_operate", models.BooleanField(default=True)),
                ("valid_from", models.DateTimeField()),
                ("valid_until", models.DateTimeField(blank=True, null=True)),
                ("recorded_at", models.DateTimeField(auto_now_add=True)),
                ("notes", models.CharField(blank=True, max_length=240)),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="vehicle_access_grants", to=settings.AUTH_USER_MODEL)),
                ("vehicle", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="access_grants", to="fleet.vehicle")),
            ],
            options={
                "ordering": ("-valid_from", "id"),
                "indexes": [
                    models.Index(fields=["user", "valid_from"], name="fleet_access_user_start_idx"),
                    models.Index(fields=["vehicle", "valid_from"], name="fleet_access_vehicle_start_idx"),
                ],
                "constraints": [
                    models.CheckConstraint(condition=models.Q(("valid_until__isnull", True), ("valid_until__gt", models.F("valid_from")), _connector="OR"), name="fleet_access_valid_period_chk"),
                ],
            },
        ),
        migrations.CreateModel(
            name="TrailerAccessGrant",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("authorization_type", models.CharField(max_length=24)),
                ("can_operate", models.BooleanField(default=True)),
                ("valid_from", models.DateTimeField()),
                ("valid_until", models.DateTimeField(blank=True, null=True)),
                ("recorded_at", models.DateTimeField(auto_now_add=True)),
                ("notes", models.CharField(blank=True, max_length=240)),
                ("trailer", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="access_grants", to="fleet.trailer")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="trailer_access_grants", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "ordering": ("-valid_from", "id"),
                "indexes": [
                    models.Index(fields=["user", "valid_from"], name="fleet_tr_access_user_idx"),
                    models.Index(fields=["trailer", "valid_from"], name="fleet_tr_access_trailer_idx"),
                ],
                "constraints": [
                    models.CheckConstraint(condition=models.Q(("valid_until__isnull", True), ("valid_until__gt", models.F("valid_from")), _connector="OR"), name="fleet_tr_access_period_chk"),
                ],
            },
        ),
        migrations.CreateModel(
            name="CombinationTrailer",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("position_sequence", models.PositiveSmallIntegerField()),
                ("combination", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="trailer_links", to="fleet.vehiclecombination")),
                ("trailer", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="combination_links", to="fleet.trailer")),
            ],
            options={
                "ordering": ("combination_id", "position_sequence"),
                "constraints": [
                    models.UniqueConstraint(fields=("combination", "position_sequence"), name="fleet_combo_trailer_seq_uniq"),
                    models.UniqueConstraint(fields=("combination", "trailer"), name="fleet_combo_trailer_uniq"),
                    models.CheckConstraint(condition=models.Q(("position_sequence__gte", 1)), name="fleet_combo_trailer_pos_chk"),
                ],
            },
        ),
        migrations.CreateModel(
            name="VehicleConfigurationSnapshot",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("revision", models.PositiveIntegerField()),
                ("captured_at", models.DateTimeField()),
                ("configuration", models.JSONField()),
                ("sha256", models.CharField(max_length=64)),
                ("source", models.CharField(default="DRIVER_ENTERED", max_length=24)),
                ("combination", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="snapshots", to="fleet.vehiclecombination")),
            ],
            options={
                "ordering": ("combination_id", "revision"),
                "indexes": [models.Index(fields=["combination", "captured_at"], name="fleet_snapshot_time_idx")],
                "constraints": [models.UniqueConstraint(fields=("combination", "revision"), name="fleet_snapshot_revision_uniq")],
            },
        ),
    ]
