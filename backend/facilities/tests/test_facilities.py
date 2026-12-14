from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from facilities.services import (
    add_schedule_exception, create_schedule_revision, evaluate_facility_schedule,
    record_facility_verification, review_source_record, start_facility_ingestion_run,
    add_facility_ingestion_candidate, review_facility_candidate, finish_facility_ingestion_run,
    validate_facility_candidate,
)
from facilities.models import (
    AccessDirection, AccessPointKind, AvailabilityState, Facility, FacilityAccessPoint,
    FacilityCategory, FacilityCorrection, FacilityMaterialOffering, FacilityOperator,
    FacilityOperatorAlias, FacilityService, FacilitySite, FacilityVerificationEvent,
    Material, ServiceKind, SourceRecord, VerificationState,
    FacilitySchedule, ScheduleException, ScheduleExceptionKind, ScheduleExceptionScope,
    ScheduleWindow, ScheduleWindowKind, SourceApprovalDecision, IngestionRunState,
    FacilityCandidateState, FacilityIngestionCandidate, FacilityCandidateReviewEvent,
)


class FacilityIdentityTests(TestCase):
    def setUp(self):
        self.operator = FacilityOperator.objects.create(legal_name="Example Materials LLC")
        self.facility = Facility.objects.create(
            operator=self.operator, name="Example Quarry", category=FacilityCategory.QUARRY,
        )

    def test_operator_alias_normalizes_whitespace_and_case(self):
        alias = FacilityOperatorAlias.objects.create(operator=self.operator, alias="  EXAMPLE   MATERIALS ")
        self.assertEqual(alias.normalized_alias, "example materials")

    def test_site_timezone_must_be_valid_iana(self):
        site = FacilitySite(
            facility=self.facility, address_line_1="100 Quarry Road",
            locality="Joliet", administrative_area="IL", timezone="Not/AZone",
        )
        with self.assertRaises(ValidationError):
            site.full_clean()

    def test_site_requires_coordinate_pair(self):
        with self.assertRaises(IntegrityError):
            FacilitySite.objects.create(
                facility=self.facility, address_line_1="100 Quarry Road",
                locality="Joliet", administrative_area="IL", timezone="America/Chicago",
                latitude="41.500000",
            )

    def test_site_keeps_local_time_zone(self):
        site = FacilitySite.objects.create(
            facility=self.facility, address_line_1="100 Quarry Road",
            locality="Joliet", administrative_area="IL", timezone="America/Chicago",
        )
        self.assertEqual(ZoneInfo(site.timezone).key, "America/Chicago")

    def test_access_point_is_distinct_from_site(self):
        site = FacilitySite.objects.create(
            facility=self.facility, address_line_1="100 Quarry Road",
            locality="Joliet", administrative_area="IL", timezone="America/Chicago",
            latitude="41.500000", longitude="-88.100000",
        )
        entrance = FacilityAccessPoint.objects.create(
            site=site, kind=AccessPointKind.TRUCK_ENTRANCE,
            latitude="41.501000", longitude="-88.101000", direction=AccessDirection.INBOUND,
        )
        self.assertNotEqual(entrance.latitude, site.latitude)
        self.assertEqual(entrance.site_id, site.pk)

    def test_services_and_materials_are_independent_records(self):
        site = FacilitySite.objects.create(
            facility=self.facility, address_line_1="100 Quarry Road",
            locality="Joliet", administrative_area="IL", timezone="America/Chicago",
        )
        service = FacilityService.objects.create(site=site, kind=ServiceKind.SCALE)
        material = Material.objects.create(code="ca6", name="CA-6")
        offering = FacilityMaterialOffering.objects.create(
            site=site, material=material, availability=AvailabilityState.CONFIRMED,
        )
        self.assertEqual(service.kind, ServiceKind.SCALE)
        self.assertEqual(offering.material_id, material.pk)

    def test_unknown_material_availability_is_not_assumed_confirmed(self):
        site = FacilitySite.objects.create(
            facility=self.facility, address_line_1="100 Quarry Road",
            locality="Joliet", administrative_area="IL", timezone="America/Chicago",
        )
        material = Material.objects.create(code="stone", name="Stone")
        offering = FacilityMaterialOffering.objects.create(site=site, material=material)
        self.assertEqual(offering.availability, AvailabilityState.UNKNOWN)
        self.assertEqual(offering.verification_state, VerificationState.UNVERIFIED)

    def test_source_record_preserves_original_payload_and_approval(self):
        source = SourceRecord.objects.create(
            source_kind="PUBLIC_WEBSITE", source_name="Facility page",
            retrieved_at=timezone.now(), original_payload={"hours_text": "Mon-Fri 6-4"},
        )
        self.assertFalse(source.use_approved)
        self.assertEqual(source.original_payload["hours_text"], "Mon-Fri 6-4")

    def test_verification_events_are_append_only(self):
        user = User.objects.create_user(email="reviewer@example.com", password="test-password-123")
        event = FacilityVerificationEvent.objects.create(
            content_type=ContentType.objects.get_for_model(self.facility),
            object_id=self.facility.pk, state=VerificationState.VERIFIED,
            reviewed_by=user, reviewed_at=timezone.now(),
        )
        with self.assertRaises(ValidationError):
            event.save()
        with self.assertRaises(ValidationError):
            event.delete()

    def test_corrections_do_not_overwrite_canonical_facility(self):
        user = User.objects.create_user(email="driver@example.com", password="test-password-123")
        correction = FacilityCorrection.objects.create(
            content_type=ContentType.objects.get_for_model(self.facility),
            object_id=self.facility.pk, submitted_by=user,
            proposed_changes={"name": "Corrected Quarry Name"},
        )
        self.assertEqual(self.facility.name, "Example Quarry")
        with self.assertRaises(ValidationError):
            correction.save()

    def test_site_effective_period_must_be_positive(self):
        now = timezone.now()
        site = FacilitySite(
            facility=self.facility, address_line_1="100 Quarry Road",
            locality="Joliet", administrative_area="IL", timezone="America/Chicago",
            effective_from=now, effective_until=now - timedelta(minutes=1),
        )
        with self.assertRaises(ValidationError):
            site.full_clean()


class FacilityServiceTests(TestCase):
    def setUp(self):
        self.operator = FacilityOperator.objects.create(legal_name="Example Materials LLC")
        self.facility = Facility.objects.create(
            operator=self.operator, name="Example Quarry", category=FacilityCategory.QUARRY,
        )

    def test_correction_service_records_proposal_without_overwriting_subject(self):
        from facilities.services import submit_facility_correction

        user = User.objects.create_user(email="correction@example.com", password="test-password-123")
        correction = submit_facility_correction(
            subject=self.facility,
            submitted_by=user,
            proposed_changes={"name": "New Quarry Name"},
            evidence={"driver_note": "Sign at entrance uses this name"},
        )
        self.facility.refresh_from_db()
        self.assertEqual(self.facility.name, "Example Quarry")
        self.assertEqual(correction.proposed_changes["name"], "New Quarry Name")

    def test_correction_service_rejects_empty_change_set(self):
        from facilities.services import submit_facility_correction

        user = User.objects.create_user(email="empty-correction@example.com", password="test-password-123")
        with self.assertRaises(ValidationError):
            submit_facility_correction(subject=self.facility, submitted_by=user, proposed_changes={})

    def test_verification_service_updates_state_and_appends_event(self):
        from facilities.services import record_facility_verification

        user = User.objects.create_user(email="verify@example.com", password="test-password-123")
        event = record_facility_verification(
            subject=self.facility,
            state=VerificationState.VERIFIED,
            reviewed_by=user,
            notes="Compared with current operator source.",
        )
        self.facility.refresh_from_db()
        self.assertEqual(self.facility.verification_state, VerificationState.VERIFIED)
        self.assertEqual(event.state, VerificationState.VERIFIED)
        self.assertEqual(FacilityVerificationEvent.objects.filter(object_id=self.facility.pk).count(), 1)

    def test_verification_service_rejects_unknown_state(self):
        from facilities.services import record_facility_verification

        with self.assertRaises(ValidationError):
            record_facility_verification(subject=self.facility, state="TRUST_ME")


class FacilityScheduleTests(TestCase):
    def setUp(self):
        self.facility = Facility.objects.create(name="Schedule Quarry", category=FacilityCategory.QUARRY)
        self.site = FacilitySite.objects.create(
            facility=self.facility,
            address_line_1="100 Quarry Road",
            locality="Joliet",
            administrative_area="IL",
            timezone="America/Chicago",
        )
        self.schedule = FacilitySchedule.objects.create(
            site=self.site,
            activity_kind=ServiceKind.SCALE,
            timezone="America/Chicago",
            effective_from=date(2026, 1, 1),
            verification_state=VerificationState.VERIFIED,
        )

    def arrival(self, year, month, day, hour, minute=0):
        return datetime(year, month, day, hour, minute, tzinfo=ZoneInfo("America/Chicago"))

    def add_weekday_window(self, *, weekday=0, start=time(6), end=time(16), overnight=False,
                           kind=ScheduleWindowKind.RECURRING, from_date=None, until_date=None,
                           last_admission=None, service_cutoff=None):
        return ScheduleWindow.objects.create(
            schedule=self.schedule,
            window_kind=kind,
            weekday=weekday,
            start_time=start,
            end_time=end,
            ends_next_day=overnight,
            effective_from=from_date,
            effective_until=until_date,
            last_admission_time=last_admission,
            service_start_cutoff=service_cutoff,
            verification_state=VerificationState.VERIFIED,
        )

    def test_verified_weekday_window_is_open(self):
        self.add_weekday_window()
        result = evaluate_facility_schedule(
            schedule=self.schedule, arrival_at=self.arrival(2026, 12, 14, 9),
        )
        self.assertEqual(result.state, "OPEN")

    def test_arrival_outside_verified_window_is_closed(self):
        self.add_weekday_window()
        result = evaluate_facility_schedule(
            schedule=self.schedule, arrival_at=self.arrival(2026, 12, 14, 17),
        )
        self.assertEqual(result.state, "CLOSED")

    def test_last_admission_cutoff_returns_conditional(self):
        self.add_weekday_window(last_admission=time(15))
        result = evaluate_facility_schedule(
            schedule=self.schedule, arrival_at=self.arrival(2026, 12, 14, 15, 30),
        )
        self.assertEqual(result.state, "CONDITIONAL")
        self.assertIn("last-admission", result.reason)

    def test_overnight_window_continues_after_midnight(self):
        self.add_weekday_window(start=time(22), end=time(4), overnight=True)
        result = evaluate_facility_schedule(
            schedule=self.schedule, arrival_at=self.arrival(2026, 12, 15, 2),
        )
        self.assertEqual(result.state, "OPEN")

    def test_seasonal_window_takes_precedence_over_recurring(self):
        self.add_weekday_window(start=time(6), end=time(18))
        self.add_weekday_window(
            start=time(8), end=time(12), kind=ScheduleWindowKind.SEASONAL,
            from_date=date(2026, 12, 1), until_date=date(2026, 12, 31),
        )
        early = evaluate_facility_schedule(
            schedule=self.schedule, arrival_at=self.arrival(2026, 12, 14, 7),
        )
        midday = evaluate_facility_schedule(
            schedule=self.schedule, arrival_at=self.arrival(2026, 12, 14, 9),
        )
        self.assertEqual(early.state, "CLOSED")
        self.assertEqual(midday.state, "OPEN")

    def test_holiday_closed_exception_overrides_regular_hours(self):
        self.add_weekday_window()
        ScheduleException.objects.create(
            schedule=self.schedule, exception_date=date(2026, 12, 14),
            scope=ScheduleExceptionScope.HOLIDAY, kind=ScheduleExceptionKind.CLOSED,
            reason="Holiday closure", verification_state=VerificationState.VERIFIED,
        )
        result = evaluate_facility_schedule(
            schedule=self.schedule, arrival_at=self.arrival(2026, 12, 14, 9),
        )
        self.assertEqual(result.state, "CLOSED")
        self.assertIn("Holiday closure", result.reason)

    def test_temporary_exception_overrides_holiday_exception(self):
        self.add_weekday_window()
        ScheduleException.objects.create(
            schedule=self.schedule, exception_date=date(2026, 12, 14),
            scope=ScheduleExceptionScope.HOLIDAY, kind=ScheduleExceptionKind.CLOSED,
            verification_state=VerificationState.VERIFIED,
        )
        ScheduleException.objects.create(
            schedule=self.schedule, exception_date=date(2026, 12, 14),
            scope=ScheduleExceptionScope.TEMPORARY, kind=ScheduleExceptionKind.REPLACE,
            start_time=time(8), end_time=time(12),
            verification_state=VerificationState.VERIFIED,
        )
        result = evaluate_facility_schedule(
            schedule=self.schedule, arrival_at=self.arrival(2026, 12, 14, 9),
        )
        self.assertEqual(result.state, "OPEN")
        self.assertEqual(len(result.exception_ids), 1)

    def test_unverified_exception_is_not_treated_as_official_hours(self):
        self.add_weekday_window()
        ScheduleException.objects.create(
            schedule=self.schedule, exception_date=date(2026, 12, 14),
            scope=ScheduleExceptionScope.TEMPORARY, kind=ScheduleExceptionKind.CLOSED,
            verification_state=VerificationState.UNVERIFIED,
        )
        result = evaluate_facility_schedule(
            schedule=self.schedule, arrival_at=self.arrival(2026, 12, 14, 9),
        )
        self.assertEqual(result.state, "UNVERIFIED")

    def test_conflicted_schedule_never_returns_open(self):
        self.schedule.verification_state = VerificationState.CONFLICTED
        self.schedule.save(update_fields=("verification_state", "updated_at"))
        self.add_weekday_window()
        result = evaluate_facility_schedule(
            schedule=self.schedule, arrival_at=self.arrival(2026, 12, 14, 9),
        )
        self.assertEqual(result.state, "CONFLICTED")

    def test_naive_arrival_datetime_is_rejected(self):
        with self.assertRaises(ValidationError):
            evaluate_facility_schedule(
                schedule=self.schedule, arrival_at=datetime(2026, 12, 14, 9),
            )


    def test_schedule_window_is_immutable_after_creation(self):
        window = self.add_weekday_window()
        window.end_time = time(17)
        with self.assertRaises(ValidationError):
            window.save()

    def test_schedule_exception_is_immutable_after_creation(self):
        exception = ScheduleException.objects.create(
            schedule=self.schedule,
            exception_date=date(2026, 12, 14),
            scope=ScheduleExceptionScope.HOLIDAY,
            kind=ScheduleExceptionKind.CLOSED,
            verification_state=VerificationState.VERIFIED,
        )
        with self.assertRaises(ValidationError):
            exception.delete()

    def test_schedule_revision_service_creates_next_revision(self):
        schedule, windows = create_schedule_revision(
            site=self.site,
            activity_kind=ServiceKind.SCALE,
            effective_from=date(2027, 1, 1),
            windows=[{
                "window_kind": ScheduleWindowKind.RECURRING,
                "weekday": 0,
                "start_time": time(6),
                "end_time": time(16),
                "verification_state": VerificationState.VERIFIED,
            }],
        )
        self.assertEqual(schedule.revision, 2)
        self.schedule.refresh_from_db()
        self.assertEqual(self.schedule.effective_until, date(2027, 1, 1))
        self.assertEqual(len(windows), 1)

    def test_schedule_exception_service_validates_required_hours(self):
        with self.assertRaises(ValidationError):
            add_schedule_exception(
                schedule=self.schedule,
                exception_date=date(2026, 12, 14),
                scope=ScheduleExceptionScope.TEMPORARY,
                kind=ScheduleExceptionKind.REPLACE,
                verification_state=VerificationState.VERIFIED,
            )

    def test_schedule_window_can_receive_append_only_verification_event(self):
        window = self.add_weekday_window()
        event = record_facility_verification(
            subject=window,
            state=VerificationState.STALE,
            reviewed_at=self.arrival(2026, 12, 14, 8),
        )
        window.refresh_from_db()
        self.assertEqual(window.verification_state, VerificationState.STALE)
        self.assertEqual(event.state, VerificationState.STALE)


    def test_seasonal_overnight_window_keeps_precedence_after_midnight(self):
        self.add_weekday_window(
            start=time(22), end=time(4), overnight=True,
            kind=ScheduleWindowKind.SEASONAL,
            from_date=date(2026, 12, 1), until_date=date(2026, 12, 31),
        )
        result = evaluate_facility_schedule(
            schedule=self.schedule, arrival_at=self.arrival(2026, 12, 15, 2),
        )
        self.assertEqual(result.state, "OPEN")


class FacilityIngestionTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(email="ingest-reviewer@example.com", password="test-password-123")
        self.source = SourceRecord.objects.create(
            source_kind="PUBLIC_WEBSITE",
            source_name="Example facility directory",
            retrieved_at=timezone.now(),
            original_payload={"directory_version": "2026-12"},
        )

    def test_source_use_requires_explicit_approval_and_is_audited(self):
        self.assertFalse(self.source.use_approved)
        event = review_source_record(
            source_record=self.source,
            decision=SourceApprovalDecision.APPROVED,
            reviewed_by=self.user,
            notes="Terms reviewed for permitted use.",
        )
        self.source.refresh_from_db()
        self.assertTrue(self.source.use_approved)
        self.assertEqual(event.decision, SourceApprovalDecision.APPROVED)
        review_source_record(
            source_record=self.source,
            decision=SourceApprovalDecision.REVOKED,
            reviewed_by=self.user,
            notes="Permission withdrawn.",
        )
        self.source.refresh_from_db()
        self.assertFalse(self.source.use_approved)

    def test_ingestion_run_preserves_candidate_without_publishing_facility(self):
        run = start_facility_ingestion_run(source_record=self.source, initiated_by=self.user)
        candidate = add_facility_ingestion_candidate(
            run=run,
            source_item_identifier="facility-001",
            content_sha256="a" * 64,
            original_payload={"name": "Example Quarry", "hours": "Mon-Fri 6-4"},
            normalized_payload={"facility_name": "Example Quarry", "category": "QUARRY"},
        )
        self.assertEqual(candidate.state, FacilityCandidateState.RECEIVED)
        run.refresh_from_db()
        self.assertEqual(run.candidates_received, 1)
        self.assertEqual(Facility.objects.filter(name="Example Quarry").count(), 0)

    def test_candidate_review_is_audited_and_does_not_publish(self):
        run = start_facility_ingestion_run(source_record=self.source, initiated_by=self.user)
        candidate = add_facility_ingestion_candidate(
            run=run,
            content_sha256="b" * 64,
            original_payload={"name": "Candidate Quarry"},
        )
        validate_facility_candidate(
            candidate=candidate,
            normalized_payload={
                "facility_name": "Candidate Quarry", "category": "QUARRY",
                "address_line_1": "10 Quarry Road", "locality": "Joliet",
                "administrative_area": "IL", "timezone": "America/Chicago",
            },
        )
        event = review_facility_candidate(
            candidate=candidate,
            new_state=FacilityCandidateState.ACCEPTED,
            reviewed_by=self.user,
            notes="Candidate is suitable for human publication review.",
        )
        candidate.refresh_from_db()
        run.refresh_from_db()
        self.assertEqual(candidate.state, FacilityCandidateState.ACCEPTED)
        self.assertEqual(run.candidates_accepted, 1)
        self.assertEqual(event.previous_state, FacilityCandidateState.VALIDATED)
        self.assertEqual(event.new_state, FacilityCandidateState.ACCEPTED)
        self.assertEqual(Facility.objects.filter(name="Candidate Quarry").count(), 0)

    def test_candidate_rejection_is_recorded(self):
        run = start_facility_ingestion_run(source_record=self.source)
        candidate = add_facility_ingestion_candidate(
            run=run, content_sha256="c" * 64, original_payload={"name": "Bad candidate"},
        )
        validate_facility_candidate(
            candidate=candidate,
            normalized_payload={
                "facility_name": "Bad candidate", "category": "QUARRY",
                "address_line_1": "10 Quarry Road", "locality": "Joliet",
                "administrative_area": "IL", "timezone": "America/Chicago",
            },
        )
        review_facility_candidate(
            candidate=candidate,
            new_state=FacilityCandidateState.REJECTED,
            reviewed_by=self.user,
            notes="Duplicate listing.",
        )
        run.refresh_from_db()
        self.assertEqual(run.candidates_rejected, 1)

    def test_candidate_cannot_be_added_to_finished_run(self):
        run = start_facility_ingestion_run(source_record=self.source)
        finish_facility_ingestion_run(run=run, state=IngestionRunState.COMPLETED)
        with self.assertRaises(ValidationError):
            add_facility_ingestion_candidate(
                run=run, content_sha256="d" * 64, original_payload={"name": "Too late"},
            )

    def test_ingestion_candidate_requires_sha256_digest(self):
        run = start_facility_ingestion_run(source_record=self.source)
        with self.assertRaises(ValidationError):
            add_facility_ingestion_candidate(
                run=run, content_sha256="not-a-hash", original_payload={"name": "Invalid"},
            )

    def test_ingestion_run_can_finish_only_in_terminal_state(self):
        run = start_facility_ingestion_run(source_record=self.source)
        with self.assertRaises(ValidationError):
            finish_facility_ingestion_run(run=run, state=IngestionRunState.RUNNING)
        finished = finish_facility_ingestion_run(
            run=run, state=IngestionRunState.PARTIAL, error_summary="One item failed.",
        )
        self.assertEqual(finished.state, IngestionRunState.PARTIAL)
        self.assertIsNotNone(finished.finished_at)


    def test_candidate_validation_requires_normalized_facility_and_site_data(self):
        run = start_facility_ingestion_run(source_record=self.source)
        candidate = add_facility_ingestion_candidate(
            run=run, content_sha256="e" * 64, original_payload={"name": "Validated Quarry"},
        )
        validated = validate_facility_candidate(
            candidate=candidate,
            normalized_payload={
                "facility_name": "Validated Quarry", "category": "QUARRY",
                "address_line_1": "10 Quarry Road", "locality": "Joliet",
                "administrative_area": "IL", "timezone": "America/Chicago",
                "latitude": "41.500000", "longitude": "-88.100000",
            },
        )
        self.assertEqual(validated.state, FacilityCandidateState.VALIDATED)
        self.assertEqual(validated.normalized_payload["facility_name"], "Validated Quarry")

    def test_candidate_validation_rejects_partial_coordinates(self):
        run = start_facility_ingestion_run(source_record=self.source)
        candidate = add_facility_ingestion_candidate(
            run=run, content_sha256="f" * 64, original_payload={"name": "Invalid Quarry"},
        )
        with self.assertRaises(ValidationError):
            validate_facility_candidate(
                candidate=candidate,
                normalized_payload={
                    "facility_name": "Invalid Quarry", "category": "QUARRY",
                    "address_line_1": "10 Quarry Road", "locality": "Joliet",
                    "administrative_area": "IL", "timezone": "America/Chicago",
                    "latitude": "41.5",
                },
            )
