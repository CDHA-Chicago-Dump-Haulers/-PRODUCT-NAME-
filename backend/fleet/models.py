import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class VehicleCategory(models.TextChoices):
    STRAIGHT_TRUCK = "STRAIGHT_TRUCK", "Straight truck"
    TRACTOR = "TRACTOR", "Tractor"
    OTHER_POWERED = "OTHER_POWERED", "Other powered vehicle"


class EquipmentStatus(models.TextChoices):
    ACTIVE = "ACTIVE", "Active"
    INACTIVE = "INACTIVE", "Inactive"
    RETIRED = "RETIRED", "Retired"


class TrailerCategory(models.TextChoices):
    DUMP = "DUMP", "Dump"
    FLATBED = "FLATBED", "Flatbed"
    LOWBOY = "LOWBOY", "Lowboy"
    TANK = "TANK", "Tank"
    OTHER = "OTHER", "Other"


class AxleGroupKind(models.TextChoices):
    SINGLE = "SINGLE", "Single axle group"
    TANDEM = "TANDEM", "Tandem"
    TRIDEM = "TRIDEM", "Tridem"
    OTHER = "OTHER", "Other"


class AxleKind(models.TextChoices):
    STEER = "STEER", "Steer"
    DRIVE = "DRIVE", "Drive"
    LIFT = "LIFT", "Lift"
    OTHER = "OTHER", "Other"


class Vehicle(models.Model):
    """Powered vehicle identity and current physical/equipment facts."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        null=True, blank=True, related_name="owned_vehicles",
    )
    owner_company = models.ForeignKey(
        "accounts.Company", on_delete=models.PROTECT,
        null=True, blank=True, related_name="owned_vehicles",
    )
    category = models.CharField(max_length=24, choices=VehicleCategory.choices)
    manufacturer = models.CharField(max_length=100, blank=True)
    model_name = models.CharField(max_length=100, blank=True)
    model_year = models.PositiveSmallIntegerField(null=True, blank=True)
    vin = models.CharField(max_length=32, blank=True)
    unit_number = models.CharField(max_length=40, blank=True)
    plate_number = models.CharField(max_length=24, blank=True)
    plate_jurisdiction = models.CharField(max_length=80, blank=True)
    status = models.CharField(max_length=12, choices=EquipmentStatus.choices, default=EquipmentStatus.ACTIVE)
    length_mm = models.PositiveIntegerField(null=True, blank=True)
    width_mm = models.PositiveIntegerField(null=True, blank=True)
    height_mm = models.PositiveIntegerField(null=True, blank=True)
    empty_weight_kg = models.PositiveIntegerField(null=True, blank=True)
    manufacturer_gvwr_kg = models.PositiveIntegerField(null=True, blank=True)
    registered_gross_weight_kg = models.PositiveIntegerField(null=True, blank=True)
    operational_gross_limit_kg = models.PositiveIntegerField(null=True, blank=True)
    payload_capacity_kg = models.PositiveIntegerField(null=True, blank=True)
    fuel_tank_capacity_l = models.DecimalField(max_digits=9, decimal_places=2, null=True, blank=True)
    average_fuel_economy_mpg_us = models.DecimalField(max_digits=7, decimal_places=3, null=True, blank=True)
    fuel_economy_source = models.CharField(max_length=24, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("unit_number", "id")
        constraints = [
            models.CheckConstraint(
                condition=(Q(owner_user__isnull=False, owner_company__isnull=True) | Q(owner_user__isnull=True, owner_company__isnull=False)),
                name="fleet_vehicle_one_owner_chk",
            ),
            models.UniqueConstraint(
                fields=("vin",), condition=~Q(vin=""), name="fleet_vehicle_vin_uniq",
            ),
            models.CheckConstraint(
                condition=Q(model_year__isnull=True) | Q(model_year__gte=1900, model_year__lte=2100),
                name="fleet_vehicle_year_chk",
            ),
        ]
        indexes = [
            models.Index(fields=("owner_user", "status"), name="fleet_vehicle_user_status_idx"),
            models.Index(fields=("owner_company", "status"), name="fleet_vehicle_co_status_idx"),
        ]

    def clean(self):
        super().clean()
        if bool(self.owner_user_id) == bool(self.owner_company_id):
            raise ValidationError("A vehicle must have exactly one legal owner: a user or a company.")
        if self.category == VehicleCategory.STRAIGHT_TRUCK:
            axle_count = sum(group.axle_count for group in self.axle_assemblies.all()) if not self._state.adding else 0
            if axle_count and axle_count < 2:
                raise ValidationError({"category": "A straight truck must have at least two physical axles."})

    def __str__(self):
        return self.unit_number or f"{self.get_category_display()} {self.pk}"


class Trailer(models.Model):
    """Trailer identity; physical configuration is represented by axle assemblies and snapshots."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner_user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        null=True, blank=True, related_name="owned_trailers",
    )
    owner_company = models.ForeignKey(
        "accounts.Company", on_delete=models.PROTECT,
        null=True, blank=True, related_name="owned_trailers",
    )
    category = models.CharField(max_length=16, choices=TrailerCategory.choices, default=TrailerCategory.OTHER)
    manufacturer = models.CharField(max_length=100, blank=True)
    model_name = models.CharField(max_length=100, blank=True)
    model_year = models.PositiveSmallIntegerField(null=True, blank=True)
    vin = models.CharField(max_length=32, blank=True)
    unit_number = models.CharField(max_length=40, blank=True)
    plate_number = models.CharField(max_length=24, blank=True)
    plate_jurisdiction = models.CharField(max_length=80, blank=True)
    status = models.CharField(max_length=12, choices=EquipmentStatus.choices, default=EquipmentStatus.ACTIVE)
    length_mm = models.PositiveIntegerField(null=True, blank=True)
    width_mm = models.PositiveIntegerField(null=True, blank=True)
    height_mm = models.PositiveIntegerField(null=True, blank=True)
    empty_weight_kg = models.PositiveIntegerField(null=True, blank=True)
    manufacturer_gvwr_kg = models.PositiveIntegerField(null=True, blank=True)
    registered_gross_weight_kg = models.PositiveIntegerField(null=True, blank=True)
    operational_gross_limit_kg = models.PositiveIntegerField(null=True, blank=True)
    payload_capacity_kg = models.PositiveIntegerField(null=True, blank=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("unit_number", "id")
        constraints = [
            models.CheckConstraint(
                condition=(Q(owner_user__isnull=False, owner_company__isnull=True) | Q(owner_user__isnull=True, owner_company__isnull=False)),
                name="fleet_trailer_one_owner_chk",
            ),
            models.UniqueConstraint(
                fields=("vin",), condition=~Q(vin=""), name="fleet_trailer_vin_uniq",
            ),
        ]
        indexes = [
            models.Index(fields=("owner_user", "status"), name="fleet_trailer_user_status_idx"),
            models.Index(fields=("owner_company", "status"), name="fleet_trailer_co_status_idx"),
        ]

    def clean(self):
        super().clean()
        if bool(self.owner_user_id) == bool(self.owner_company_id):
            raise ValidationError("A trailer must have exactly one legal owner: a user or a company.")

    def __str__(self):
        return self.unit_number or f"{self.get_category_display()} {self.pk}"


class AxleAssembly(models.Model):
    """An axle group attached to exactly one powered vehicle or trailer."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, null=True, blank=True, related_name="axle_assemblies")
    trailer = models.ForeignKey(Trailer, on_delete=models.PROTECT, null=True, blank=True, related_name="axle_assemblies")
    group_kind = models.CharField(max_length=8, choices=AxleGroupKind.choices)
    position_sequence = models.PositiveSmallIntegerField()
    axle_count = models.PositiveSmallIntegerField()
    rated_capacity_kg = models.PositiveIntegerField(null=True, blank=True)
    group_spacing_mm = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("position_sequence", "id")
        constraints = [
            models.CheckConstraint(
                condition=(Q(vehicle__isnull=False, trailer__isnull=True) | Q(vehicle__isnull=True, trailer__isnull=False)),
                name="fleet_axle_one_parent_chk",
            ),
            models.UniqueConstraint(fields=("vehicle", "position_sequence"), condition=Q(vehicle__isnull=False), name="fleet_axle_vehicle_seq_uniq"),
            models.UniqueConstraint(fields=("trailer", "position_sequence"), condition=Q(trailer__isnull=False), name="fleet_axle_trailer_seq_uniq"),
            models.CheckConstraint(condition=Q(axle_count__gte=1), name="fleet_axle_count_positive_chk"),
            models.CheckConstraint(condition=Q(position_sequence__gte=1), name="fleet_axle_group_pos_chk"),
        ]
        indexes = [
            models.Index(fields=("vehicle", "position_sequence"), name="fleet_axle_vehicle_pos_idx"),
            models.Index(fields=("trailer", "position_sequence"), name="fleet_axle_trailer_pos_idx"),
        ]

    def clean(self):
        super().clean()
        if bool(self.vehicle_id) == bool(self.trailer_id):
            raise ValidationError("An axle assembly must belong to exactly one vehicle or trailer.")
        expected = {AxleGroupKind.SINGLE: 1, AxleGroupKind.TANDEM: 2, AxleGroupKind.TRIDEM: 3}
        if self.group_kind in expected and self.axle_count != expected[self.group_kind]:
            raise ValidationError({"axle_count": f"{self.get_group_kind_display()} groups require {expected[self.group_kind]} physical axles."})

    def __str__(self):
        return f"{self.get_group_kind_display()} group {self.position_sequence}"


class AxlePosition(models.Model):
    """One physical axle; a tandem/tridem is never stored as a single axle."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    assembly = models.ForeignKey(AxleAssembly, on_delete=models.PROTECT, related_name="axles")
    sequence_number = models.PositiveSmallIntegerField()
    axle_kind = models.CharField(max_length=8, choices=AxleKind.choices, default=AxleKind.OTHER)
    steerable = models.BooleanField(default=False)
    driven = models.BooleanField(default=False)
    liftable = models.BooleanField(default=False)
    tire_count = models.PositiveSmallIntegerField(null=True, blank=True)
    spacing_from_previous_mm = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        ordering = ("assembly_id", "sequence_number")
        constraints = [
            models.UniqueConstraint(fields=("assembly", "sequence_number"), name="fleet_axle_pos_seq_uniq"),
            models.CheckConstraint(condition=Q(sequence_number__gte=1), name="fleet_axle_pos_seq_positive_chk"),
        ]

    def __str__(self):
        return f"{self.assembly_id} axle {self.sequence_number}"


class VehicleAccessGrant(models.Model):
    """Explicit permission to operate a vehicle; ownership/employer identity grants none implicitly."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name="access_grants")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="vehicle_access_grants")
    authorization_type = models.CharField(max_length=24)
    can_operate = models.BooleanField(default=True)
    valid_from = models.DateTimeField()
    valid_until = models.DateTimeField(null=True, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)
    notes = models.CharField(max_length=240, blank=True)

    class Meta:
        ordering = ("-valid_from", "id")
        indexes = [
            models.Index(fields=("user", "valid_from"), name="fleet_access_user_start_idx"),
            models.Index(fields=("vehicle", "valid_from"), name="fleet_access_vehicle_start_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(valid_until__isnull=True) | Q(valid_until__gt=models.F("valid_from")),
                name="fleet_access_valid_period_chk",
            ),
        ]

    def __str__(self):
        return f"{self.user_id} → {self.vehicle_id}"


class TrailerAccessGrant(models.Model):
    """Explicit permission to use a trailer; company ownership is not an access grant."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    trailer = models.ForeignKey(Trailer, on_delete=models.PROTECT, related_name="access_grants")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="trailer_access_grants")
    authorization_type = models.CharField(max_length=24)
    can_operate = models.BooleanField(default=True)
    valid_from = models.DateTimeField()
    valid_until = models.DateTimeField(null=True, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)
    notes = models.CharField(max_length=240, blank=True)

    class Meta:
        ordering = ("-valid_from", "id")
        indexes = [
            models.Index(fields=("user", "valid_from"), name="fleet_tr_access_user_idx"),
            models.Index(fields=("trailer", "valid_from"), name="fleet_tr_access_trailer_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(valid_until__isnull=True) | Q(valid_until__gt=models.F("valid_from")),
                name="fleet_tr_access_period_chk",
            ),
        ]


class VehicleCombination(models.Model):
    """A named powered-vehicle and ordered trailer combination."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    vehicle = models.ForeignKey(Vehicle, on_delete=models.PROTECT, related_name="combinations")
    name = models.CharField(max_length=100)
    status = models.CharField(max_length=12, choices=EquipmentStatus.choices, default=EquipmentStatus.ACTIVE)
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("vehicle_id", "name", "id")
        constraints = [
            models.UniqueConstraint(fields=("vehicle",), condition=Q(is_default=True), name="fleet_combo_default_uniq"),
        ]
        indexes = [models.Index(fields=("vehicle", "status"), name="fleet_combo_vehicle_status_idx")]

    def __str__(self):
        return f"{self.vehicle} — {self.name}"


class CombinationTrailer(models.Model):
    combination = models.ForeignKey(VehicleCombination, on_delete=models.PROTECT, related_name="trailer_links")
    trailer = models.ForeignKey(Trailer, on_delete=models.PROTECT, related_name="combination_links")
    position_sequence = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ("combination_id", "position_sequence")
        constraints = [
            models.UniqueConstraint(fields=("combination", "position_sequence"), name="fleet_combo_trailer_seq_uniq"),
            models.UniqueConstraint(fields=("combination", "trailer"), name="fleet_combo_trailer_uniq"),
            models.CheckConstraint(condition=Q(position_sequence__gte=1), name="fleet_combo_trailer_pos_chk"),
        ]


class VehicleConfigurationSnapshot(models.Model):
    """Immutable, canonical record of the physical combination used for a job or trip."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    combination = models.ForeignKey(VehicleCombination, on_delete=models.PROTECT, related_name="snapshots")
    revision = models.PositiveIntegerField()
    captured_at = models.DateTimeField()
    configuration = models.JSONField()
    sha256 = models.CharField(max_length=64)
    source = models.CharField(max_length=24, default="DRIVER_ENTERED")

    class Meta:
        ordering = ("combination_id", "revision")
        constraints = [
            models.UniqueConstraint(fields=("combination", "revision"), name="fleet_snapshot_revision_uniq"),
        ]
        indexes = [models.Index(fields=("combination", "captured_at"), name="fleet_snapshot_time_idx")]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Vehicle configuration snapshots are immutable; create a new revision.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Vehicle configuration snapshots cannot be deleted.")

    def __str__(self):
        return f"{self.combination_id} configuration v{self.revision}"


class DriverVehicleAssignment(models.Model):
    """Time-bounded record of the configuration a driver is currently operating."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    driver = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="vehicle_assignments")
    combination = models.ForeignKey(VehicleCombination, on_delete=models.PROTECT, related_name="driver_assignments")
    snapshot = models.ForeignKey(VehicleConfigurationSnapshot, on_delete=models.PROTECT, related_name="driver_assignments")
    started_at = models.DateTimeField()
    ended_at = models.DateTimeField(null=True, blank=True)
    assignment_source = models.CharField(max_length=24, default="DRIVER_SELECTED")
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("driver_id", "-started_at")
        constraints = [
            models.UniqueConstraint(
                fields=("driver",),
                condition=Q(ended_at__isnull=True),
                name="fleet_driver_one_active_assignment_uniq",
            ),
            models.CheckConstraint(
                condition=Q(ended_at__isnull=True) | Q(ended_at__gt=models.F("started_at")),
                name="fleet_driver_assignment_period_chk",
            ),
        ]
        indexes = [
            models.Index(fields=("driver", "started_at"), name="fleet_assign_user_start_idx"),
            models.Index(fields=("combination", "started_at"), name="fleet_assign_combo_start_idx"),
        ]

    def clean(self):
        super().clean()
        if self.snapshot_id and self.combination_id and self.snapshot.combination_id != self.combination_id:
            raise ValidationError({"snapshot": "The selected snapshot must belong to this vehicle combination."})

    def __str__(self):
        return f"{self.driver_id} — {self.combination_id} from {self.started_at}"
