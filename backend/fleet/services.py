import hashlib
import json

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Max, Q
from django.utils import timezone

from .models import (
    AxleGroupKind,
    DriverVehicleAssignment,
    EquipmentStatus,
    Vehicle,
    TrailerAccessGrant,
    VehicleAccessGrant,
    VehicleConfigurationSnapshot,
    VehicleCombination,
)


def can_user_operate_vehicle(*, user, vehicle, at=None):
    at = at or timezone.now()
    if vehicle.owner_user_id == user.pk:
        return True
    return VehicleAccessGrant.objects.filter(
        vehicle=vehicle,
        user=user,
        can_operate=True,
        valid_from__lte=at,
    ).filter(
        Q(valid_until__isnull=True) | Q(valid_until__gt=at)
    ).exists()


def can_user_use_trailer(*, user, trailer, at=None):
    at = at or timezone.now()
    if trailer.owner_user_id == user.pk:
        return True
    return TrailerAccessGrant.objects.filter(
        trailer=trailer,
        user=user,
        can_operate=True,
        valid_from__lte=at,
    ).filter(
        Q(valid_until__isnull=True) | Q(valid_until__gt=at)
    ).exists()


def _equipment_snapshot(equipment):
    assemblies = []
    total_axles = 0
    for group in equipment.axle_assemblies.select_for_update().order_by("position_sequence"):
        axles = list(group.axles.select_for_update().order_by("sequence_number"))
        if len(axles) != group.axle_count:
            raise ValidationError(
                f"Axle group {group.position_sequence} declares {group.axle_count} axles "
                f"but has {len(axles)} physical axle records."
            )
        expected = {
            AxleGroupKind.SINGLE: 1,
            AxleGroupKind.TANDEM: 2,
            AxleGroupKind.TRIDEM: 3,
        }
        if group.group_kind in expected and group.axle_count != expected[group.group_kind]:
            raise ValidationError("Axle group type and physical axle count do not match.")
        total_axles += len(axles)
        assemblies.append({
            "group_kind": group.group_kind,
            "position_sequence": group.position_sequence,
            "axle_count": group.axle_count,
            "rated_capacity_kg": group.rated_capacity_kg,
            "group_spacing_mm": group.group_spacing_mm,
            "axles": [
                {
                    "sequence_number": axle.sequence_number,
                    "axle_kind": axle.axle_kind,
                    "steerable": axle.steerable,
                    "driven": axle.driven,
                    "liftable": axle.liftable,
                    "tire_count": axle.tire_count,
                    "spacing_from_previous_mm": axle.spacing_from_previous_mm,
                }
                for axle in axles
            ],
        })

    if total_axles == 0:
        raise ValidationError("Add the physical axle groups and axles before creating a configuration snapshot.")
    if isinstance(equipment, Vehicle) and equipment.category == "STRAIGHT_TRUCK" and total_axles < 2:
        raise ValidationError("A straight truck must have at least two physical axles.")

    return assemblies, total_axles


def _equipment_identity(equipment):
    fields = (
        "id", "category", "manufacturer", "model_name", "model_year",
        "vin", "unit_number", "plate_number", "plate_jurisdiction",
        "length_mm", "width_mm", "height_mm", "empty_weight_kg",
        "manufacturer_gvwr_kg", "registered_gross_weight_kg",
        "operational_gross_limit_kg", "payload_capacity_kg",
    )
    return {field: (str(getattr(equipment, field)) if field == "id" else getattr(equipment, field)) for field in fields}


def _build_configuration(combination):
    vehicle = combination.vehicle
    vehicle_groups, vehicle_axle_count = _equipment_snapshot(vehicle)
    trailers = []
    for link in combination.trailer_links.select_related("trailer").order_by("position_sequence"):
        trailer = link.trailer
        groups, axle_count = _equipment_snapshot(trailer)
        trailers.append({
            "position_sequence": link.position_sequence,
            "identity": _equipment_identity(trailer),
            "axle_groups": groups,
            "physical_axle_count": axle_count,
        })

    return {
        "schema_version": 1,
        "captured_units": {
            "length": "mm",
            "mass": "kg",
            "fuel_volume": "L",
            "fuel_economy": "US_mpg",
        },
        "combination": {"id": str(combination.pk), "name": combination.name},
        "powered_vehicle": {
            "identity": _equipment_identity(vehicle),
            "axle_groups": vehicle_groups,
            "physical_axle_count": vehicle_axle_count,
            "fuel_tank_capacity_l": str(vehicle.fuel_tank_capacity_l) if vehicle.fuel_tank_capacity_l is not None else None,
            "average_fuel_economy_mpg_us": str(vehicle.average_fuel_economy_mpg_us) if vehicle.average_fuel_economy_mpg_us is not None else None,
            "fuel_economy_source": vehicle.fuel_economy_source,
        },
        "trailers": trailers,
    }


@transaction.atomic
def create_configuration_snapshot(*, user, combination, captured_at=None, source="DRIVER_ENTERED"):
    """Create the next immutable snapshot after checking explicit operating access."""
    combination = VehicleCombination.objects.select_for_update().get(pk=combination.pk)
    vehicle = Vehicle.objects.select_for_update().get(pk=combination.vehicle_id)
    combination.vehicle = vehicle
    if combination.status != EquipmentStatus.ACTIVE or combination.vehicle.status != EquipmentStatus.ACTIVE:
        raise ValidationError("Only active vehicle combinations can be snapshotted.")
    if not can_user_operate_vehicle(user=user, vehicle=combination.vehicle):
        raise PermissionDenied("This driver has no explicit authorization to operate the powered vehicle.")

    for link in combination.trailer_links.select_for_update().select_related("trailer"):
        trailer = link.trailer
        trailer = type(trailer).objects.select_for_update().get(pk=trailer.pk)
        if trailer.status != EquipmentStatus.ACTIVE:
            raise ValidationError("An inactive or retired trailer cannot be included in a new configuration snapshot.")
        if not can_user_use_trailer(user=user, trailer=trailer):
            raise PermissionDenied("This driver has no explicit authorization to use a trailer in this combination.")

    configuration = _build_configuration(combination)
    serialized = json.dumps(configuration, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    revision = (combination.snapshots.aggregate(latest=Max("revision"))["latest"] or 0) + 1
    return VehicleConfigurationSnapshot.objects.create(
        combination=combination,
        revision=revision,
        captured_at=captured_at or timezone.now(),
        configuration=configuration,
        sha256=hashlib.sha256(serialized.encode("utf-8")).hexdigest(),
        source=source,
    )


@transaction.atomic
def select_vehicle_configuration(*, user, snapshot, selected_at=None):
    """Select the latest authorized configuration and preserve assignment periods."""
    User = get_user_model()
    User.objects.select_for_update().get(pk=user.pk)
    snapshot = VehicleConfigurationSnapshot.objects.select_related(
        "combination__vehicle"
    ).get(pk=snapshot.pk)
    combination = snapshot.combination
    selected_at = selected_at or timezone.now()

    if combination.status != EquipmentStatus.ACTIVE or combination.vehicle.status != EquipmentStatus.ACTIVE:
        raise ValidationError("Only an active vehicle combination can be selected.")
    latest_snapshot_id = combination.snapshots.order_by("-revision").values_list("pk", flat=True).first()
    if latest_snapshot_id != snapshot.pk:
        raise ValidationError("Select the latest configuration snapshot; this snapshot has been superseded.")

    if not can_user_operate_vehicle(user=user, vehicle=combination.vehicle, at=selected_at):
        raise PermissionDenied("This driver has no current authorization to operate the powered vehicle.")
    for link in combination.trailer_links.select_related("trailer"):
        if link.trailer.status != EquipmentStatus.ACTIVE:
            raise ValidationError("An inactive or retired trailer cannot be selected.")
        if not can_user_use_trailer(user=user, trailer=link.trailer, at=selected_at):
            raise PermissionDenied("This driver has no current authorization to use a trailer in this combination.")

    current = DriverVehicleAssignment.objects.select_for_update().filter(
        driver=user, ended_at__isnull=True
    ).first()
    if current and current.snapshot_id == snapshot.pk:
        return current
    if current:
        if selected_at <= current.started_at:
            raise ValidationError("A replacement vehicle assignment must start after the current assignment.")
        current.ended_at = selected_at
        current.save(update_fields=("ended_at",))

    return DriverVehicleAssignment.objects.create(
        driver=user,
        combination=combination,
        snapshot=snapshot,
        started_at=selected_at,
    )
