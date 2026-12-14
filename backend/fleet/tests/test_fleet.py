from datetime import timedelta

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from accounts.models import Company, User
from fleet.models import (
    AxleAssembly,
    AxleGroupKind,
    AxleKind,
    AxlePosition,
    CombinationTrailer,
    DriverVehicleAssignment,
    EquipmentStatus,
    Trailer,
    TrailerAccessGrant,
    TrailerCategory,
    Vehicle,
    VehicleAccessGrant,
    VehicleCategory,
    VehicleCombination,
    VehicleConfigurationSnapshot,
)
from fleet.services import create_configuration_snapshot, select_vehicle_configuration


class FleetSnapshotTests(TestCase):
    def setUp(self):
        self.driver = User.objects.create_user("fleet-driver@example.com", "safe-test-password")
        self.company = Company.objects.create(legal_name="Employer Hauling Inc.")
        self.vehicle = Vehicle.objects.create(
            owner_user=self.driver,
            category=VehicleCategory.STRAIGHT_TRUCK,
            unit_number="D-101",
            manufacturer_gvwr_kg=26000,
            registered_gross_weight_kg=24000,
            average_fuel_economy_mpg_us="5.250",
        )
        self._add_group(self.vehicle, AxleGroupKind.SINGLE, 1, [AxleKind.STEER])
        self._add_group(self.vehicle, AxleGroupKind.TANDEM, 2, [AxleKind.DRIVE, AxleKind.DRIVE])
        self.combination = VehicleCombination.objects.create(vehicle=self.vehicle, name="Day cab / dump")

    def _add_group(self, equipment, kind, count, axle_kinds):
        group = AxleAssembly.objects.create(
            vehicle=equipment if isinstance(equipment, Vehicle) else None,
            trailer=equipment if isinstance(equipment, Trailer) else None,
            group_kind=kind,
            position_sequence=equipment.axle_assemblies.count() + 1,
            axle_count=count,
            rated_capacity_kg=9000 * count,
        )
        for sequence, axle_kind in enumerate(axle_kinds, start=1):
            AxlePosition.objects.create(
                assembly=group,
                sequence_number=sequence,
                axle_kind=axle_kind,
                steerable=(axle_kind == AxleKind.STEER),
                driven=(axle_kind == AxleKind.DRIVE),
                tire_count=4,
                spacing_from_previous_mm=1400 if sequence > 1 else None,
            )
        return group

    def test_owner_can_create_snapshot_of_two_axle_minimum_or_greater_truck(self):
        snapshot = create_configuration_snapshot(user=self.driver, combination=self.combination)
        self.assertEqual(snapshot.revision, 1)
        self.assertEqual(snapshot.configuration["powered_vehicle"]["physical_axle_count"], 3)
        self.assertEqual(
            [group["group_kind"] for group in snapshot.configuration["powered_vehicle"]["axle_groups"]],
            [AxleGroupKind.SINGLE, AxleGroupKind.TANDEM],
        )
        self.assertEqual(snapshot.configuration["powered_vehicle"]["average_fuel_economy_mpg_us"], "5.250")
        self.assertEqual(len(snapshot.sha256), 64)

    def test_snapshot_revisions_are_sequential_and_immutable(self):
        first = create_configuration_snapshot(user=self.driver, combination=self.combination)
        second = create_configuration_snapshot(user=self.driver, combination=self.combination)
        self.assertEqual((first.revision, second.revision), (1, 2))
        with self.assertRaises(ValidationError):
            first.save()
        with self.assertRaises(ValidationError):
            first.delete()

    def test_company_ownership_does_not_grant_driver_access(self):
        company_vehicle = Vehicle.objects.create(
            owner_company=self.company,
            category=VehicleCategory.STRAIGHT_TRUCK,
            unit_number="CO-22",
        )
        group = AxleAssembly.objects.create(
            vehicle=company_vehicle, group_kind=AxleGroupKind.TANDEM,
            position_sequence=1, axle_count=2,
        )
        for n in (1, 2):
            AxlePosition.objects.create(assembly=group, sequence_number=n)
        combination = VehicleCombination.objects.create(vehicle=company_vehicle, name="Company dump")
        with self.assertRaises(PermissionDenied):
            create_configuration_snapshot(user=self.driver, combination=combination)

    def test_explicit_vehicle_grant_allows_company_vehicle(self):
        company_vehicle = Vehicle.objects.create(
            owner_company=self.company,
            category=VehicleCategory.STRAIGHT_TRUCK,
            unit_number="CO-23",
        )
        group = AxleAssembly.objects.create(
            vehicle=company_vehicle, group_kind=AxleGroupKind.TANDEM,
            position_sequence=1, axle_count=2,
        )
        for n in (1, 2):
            AxlePosition.objects.create(assembly=group, sequence_number=n)
        combination = VehicleCombination.objects.create(vehicle=company_vehicle, name="Authorized dump")
        VehicleAccessGrant.objects.create(
            vehicle=company_vehicle,
            user=self.driver,
            authorization_type="EMPLOYER_AUTHORIZED",
            valid_from=timezone.now() - timedelta(minutes=1),
        )
        snapshot = create_configuration_snapshot(user=self.driver, combination=combination)
        self.assertEqual(snapshot.revision, 1)

    def test_expired_vehicle_grant_does_not_allow_operation(self):
        company_vehicle = Vehicle.objects.create(
            owner_company=self.company,
            category=VehicleCategory.STRAIGHT_TRUCK,
            unit_number="CO-24",
        )
        group = AxleAssembly.objects.create(
            vehicle=company_vehicle, group_kind=AxleGroupKind.TANDEM,
            position_sequence=1, axle_count=2,
        )
        for n in (1, 2):
            AxlePosition.objects.create(assembly=group, sequence_number=n)
        combination = VehicleCombination.objects.create(vehicle=company_vehicle, name="Expired grant")
        now = timezone.now()
        VehicleAccessGrant.objects.create(
            vehicle=company_vehicle, user=self.driver, authorization_type="RENTAL",
            valid_from=now - timedelta(days=2), valid_until=now - timedelta(days=1),
        )
        with self.assertRaises(PermissionDenied):
            create_configuration_snapshot(user=self.driver, combination=combination)

    def test_company_owned_trailer_requires_explicit_trailer_access(self):
        trailer = Trailer.objects.create(
            owner_company=self.company,
            category=TrailerCategory.DUMP,
            unit_number="T-1",
        )
        group = AxleAssembly.objects.create(
            trailer=trailer, group_kind=AxleGroupKind.TANDEM,
            position_sequence=1, axle_count=2,
        )
        for n in (1, 2):
            AxlePosition.objects.create(assembly=group, sequence_number=n)
        CombinationTrailer.objects.create(combination=self.combination, trailer=trailer, position_sequence=1)
        with self.assertRaises(PermissionDenied):
            create_configuration_snapshot(user=self.driver, combination=self.combination)
        TrailerAccessGrant.objects.create(
            trailer=trailer, user=self.driver, authorization_type="EMPLOYER_AUTHORIZED",
            valid_from=timezone.now() - timedelta(minutes=1),
        )
        snapshot = create_configuration_snapshot(user=self.driver, combination=self.combination)
        self.assertEqual(snapshot.configuration["trailers"][0]["physical_axle_count"], 2)

    def test_straight_truck_cannot_be_snapshotted_with_only_one_physical_axle(self):
        one_axle_vehicle = Vehicle.objects.create(
            owner_user=self.driver,
            category=VehicleCategory.STRAIGHT_TRUCK,
            unit_number="BAD-1",
        )
        group = AxleAssembly.objects.create(
            vehicle=one_axle_vehicle, group_kind=AxleGroupKind.SINGLE,
            position_sequence=1, axle_count=1,
        )
        AxlePosition.objects.create(assembly=group, sequence_number=1, axle_kind=AxleKind.STEER)
        combination = VehicleCombination.objects.create(vehicle=one_axle_vehicle, name="Invalid")
        with self.assertRaises(ValidationError):
            create_configuration_snapshot(user=self.driver, combination=combination)

    def test_group_count_must_match_physical_axle_records(self):
        bad_vehicle = Vehicle.objects.create(
            owner_user=self.driver, category=VehicleCategory.STRAIGHT_TRUCK, unit_number="BAD-2",
        )
        group = AxleAssembly.objects.create(
            vehicle=bad_vehicle, group_kind=AxleGroupKind.TANDEM,
            position_sequence=1, axle_count=2,
        )
        AxlePosition.objects.create(assembly=group, sequence_number=1)
        combination = VehicleCombination.objects.create(vehicle=bad_vehicle, name="Incomplete tandem")
        with self.assertRaises(ValidationError):
            create_configuration_snapshot(user=self.driver, combination=combination)

    def test_retired_vehicle_cannot_create_new_snapshot(self):
        self.vehicle.status = EquipmentStatus.RETIRED
        self.vehicle.save(update_fields=("status", "updated_at"))
        with self.assertRaises(ValidationError):
            create_configuration_snapshot(user=self.driver, combination=self.combination)

    def test_owner_constraint_requires_exactly_one_owner(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Vehicle.objects.create(category=VehicleCategory.STRAIGHT_TRUCK, unit_number="NO-OWNER")

    def test_driver_can_select_configuration_and_repeat_is_idempotent(self):
        snapshot = create_configuration_snapshot(user=self.driver, combination=self.combination)
        assignment = select_vehicle_configuration(user=self.driver, snapshot=snapshot)
        same_assignment = select_vehicle_configuration(user=self.driver, snapshot=snapshot)
        self.assertEqual(assignment.pk, same_assignment.pk)
        self.assertIsNone(assignment.ended_at)
        self.assertEqual(DriverVehicleAssignment.objects.filter(driver=self.driver).count(), 1)

    def test_switching_configuration_closes_previous_assignment(self):
        first_snapshot = create_configuration_snapshot(user=self.driver, combination=self.combination)
        first_assignment = select_vehicle_configuration(user=self.driver, snapshot=first_snapshot)
        self.vehicle.width_mm = 2500
        self.vehicle.save(update_fields=("width_mm", "updated_at"))
        second_snapshot = create_configuration_snapshot(user=self.driver, combination=self.combination)
        second_assignment = select_vehicle_configuration(user=self.driver, snapshot=second_snapshot)
        first_assignment.refresh_from_db()
        self.assertIsNotNone(first_assignment.ended_at)
        self.assertEqual(first_assignment.ended_at, second_assignment.started_at)
        self.assertIsNone(second_assignment.ended_at)
        self.assertEqual(second_assignment.snapshot_id, second_snapshot.pk)

    def test_superseded_snapshot_cannot_be_selected(self):
        first_snapshot = create_configuration_snapshot(user=self.driver, combination=self.combination)
        create_configuration_snapshot(user=self.driver, combination=self.combination)
        with self.assertRaises(ValidationError):
            select_vehicle_configuration(user=self.driver, snapshot=first_snapshot)

    def test_company_employer_relationship_does_not_grant_vehicle_access(self):
        from accounts.models import OperatingRole
        from accounts.services import set_operating_role

        set_operating_role(
            user=self.driver,
            operating_role=OperatingRole.COMPANY_EMPLOYED_DRIVER,
            company=self.company,
        )
        company_vehicle = Vehicle.objects.create(
            owner_company=self.company,
            category=VehicleCategory.STRAIGHT_TRUCK,
            unit_number="EMPLOYER-TRUCK",
        )
        group = AxleAssembly.objects.create(
            vehicle=company_vehicle, group_kind=AxleGroupKind.TANDEM,
            position_sequence=1, axle_count=2,
        )
        for n in (1, 2):
            AxlePosition.objects.create(assembly=group, sequence_number=n)
        combination = VehicleCombination.objects.create(vehicle=company_vehicle, name="Employer truck")
        with self.assertRaises(PermissionDenied):
            create_configuration_snapshot(user=self.driver, combination=combination)
