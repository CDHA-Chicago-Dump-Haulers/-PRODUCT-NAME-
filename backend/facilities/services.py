from django.apps import apps
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from .models import (
    FacilityCorrection,
    FacilitySite,
    FacilityVerificationEvent,
    VerificationState,
)


FACILITY_FACT_MODELS = {
    "facilityoperator",
    "facilityoperatoralias",
    "facility",
    "facilitysite",
    "facilityaccesspoint",
    "facilityservice",
    "facilitymaterialoffering",
    "facilityeligibilityrule",
    "facilityschedule",
    "schedulewindow",
    "scheduleexception",
}


def validate_site_timezone(site: FacilitySite) -> None:
    """Validate the site's IANA timezone before saving or evaluating local schedules."""
    site.full_clean()


def _get_facility_subject(*, content_type: ContentType, object_id, lock: bool = False):
    if content_type.app_label != "facilities" or content_type.model not in FACILITY_FACT_MODELS:
        raise ValidationError("Facility reviews and corrections must target a facility-domain fact.")
    model = content_type.model_class()
    if model is None:
        raise ValidationError("The selected facility fact type is no longer available.")
    queryset = model._default_manager
    if lock:
        queryset = queryset.select_for_update()
    try:
        return queryset.get(pk=object_id)
    except model.DoesNotExist:
        raise ValidationError("The selected facility fact does not exist.")


@transaction.atomic
def submit_facility_correction(*, subject, submitted_by, proposed_changes, evidence=None):
    """Submit a proposed change without mutating the canonical facility record."""
    if subject._meta.app_label != "facilities" or subject._meta.model_name not in FACILITY_FACT_MODELS:
        raise ValidationError("Corrections can only target facility-domain facts.")
    if not isinstance(proposed_changes, dict) or not proposed_changes:
        raise ValidationError("A correction must contain at least one proposed field change.")
    content_type = ContentType.objects.get_for_model(subject, for_concrete_model=False)
    _get_facility_subject(content_type=content_type, object_id=subject.pk)
    return FacilityCorrection.objects.create(
        content_type=content_type,
        object_id=subject.pk,
        submitted_by=submitted_by,
        proposed_changes=proposed_changes,
        evidence=evidence,
    )


@transaction.atomic
def record_facility_verification(
    *,
    subject,
    state: str,
    reviewed_at=None,
    reviewed_by=None,
    source_record=None,
    notes="",
):
    """Append a review event and update only the subject's current verification state."""
    if state not in VerificationState.values:
        raise ValidationError("Unknown facility verification state.")
    if subject._meta.app_label != "facilities" or subject._meta.model_name not in FACILITY_FACT_MODELS:
        raise ValidationError("Verification can only target facility-domain facts.")
    content_type = ContentType.objects.get_for_model(subject, for_concrete_model=False)
    current = _get_facility_subject(content_type=content_type, object_id=subject.pk, lock=True)
    if not hasattr(current, "verification_state"):
        raise ValidationError("This facility record does not support verification state.")
    event = FacilityVerificationEvent.objects.create(
        content_type=content_type,
        object_id=current.pk,
        state=state,
        source_record=source_record,
        reviewed_by=reviewed_by,
        reviewed_at=reviewed_at or timezone.now(),
        notes=notes,
    )
    current.verification_state = state
    update_fields = ["verification_state"]
    if any(field.name == "updated_at" for field in current._meta.fields):
        current.updated_at = timezone.now()
        update_fields.append("updated_at")
    current.save(update_fields=update_fields)
    return event


from dataclasses import asdict, dataclass
from datetime import date, datetime, time, timedelta
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .models import (
    FacilityCategory,
    FacilitySchedule,
    ScheduleException,
    ScheduleExceptionKind,
    ScheduleExceptionScope,
    ScheduleWindow,
    ScheduleWindowKind,
    SourceApprovalDecision, SourceRecordApprovalEvent,
    FacilityIngestionRun, FacilityIngestionCandidate, FacilityCandidateReviewEvent,
    IngestionRunState, FacilityCandidateState,
)


@dataclass(frozen=True)
class ScheduleEvaluation:
    state: str
    activity_kind: str
    schedule_id: str
    schedule_revision: int
    timezone: str
    evaluated_at: str
    local_arrival: str
    reason: str
    schedule_window_ids: tuple[str, ...] = ()
    exception_ids: tuple[str, ...] = ()
    source_record_ids: tuple[str, ...] = ()
    evaluation_version: str = "facility-schedule-v1"

    def to_dict(self):
        result = asdict(self)
        result["schedule_window_ids"] = list(self.schedule_window_ids)
        result["exception_ids"] = list(self.exception_ids)
        result["source_record_ids"] = list(self.source_record_ids)
        return result


def _window_covers(*, start_time, end_time, ends_next_day, weekday, local_arrival):
    current_time = local_arrival.timetz().replace(tzinfo=None)
    if local_arrival.weekday() == weekday:
        if ends_next_day:
            return current_time >= start_time
        return start_time <= current_time < end_time
    previous_weekday = (local_arrival.weekday() - 1) % 7
    return (
        ends_next_day
        and previous_weekday == weekday
        and current_time < end_time
    )


def _active_window_dates(queryset, start_date):
    return queryset.filter(
        Q(effective_from__isnull=True) | Q(effective_from__lte=start_date),
        Q(effective_until__isnull=True) | Q(effective_until__gte=start_date),
    )


def _result(schedule, arrival_at, local_arrival, state, reason, windows=(), exceptions=()):
    source_ids = set()
    if schedule.source_record_id:
        source_ids.add(str(schedule.source_record_id))
    for item in (*windows, *exceptions):
        if item.source_record_id:
            source_ids.add(str(item.source_record_id))
    return ScheduleEvaluation(
        state=state,
        activity_kind=schedule.activity_kind,
        schedule_id=str(schedule.pk),
        schedule_revision=schedule.revision,
        timezone=schedule.timezone,
        evaluated_at=arrival_at.isoformat(),
        local_arrival=local_arrival.isoformat(),
        reason=reason,
        schedule_window_ids=tuple(str(item.pk) for item in windows),
        exception_ids=tuple(str(item.pk) for item in exceptions),
        source_record_ids=tuple(sorted(source_ids)),
    )


def _evaluate_windows(*, schedule, arrival_at, local_arrival, windows, exceptions=()):
    if not windows:
        return _result(schedule, arrival_at, local_arrival, "UNKNOWN", "No schedule window is recorded for this date.")
    if any(item.verification_state == VerificationState.CONFLICTED for item in windows):
        return _result(schedule, arrival_at, local_arrival, "CONFLICTED", "Schedule windows contain conflicting information.", windows, exceptions)
    if any(item.verification_state != VerificationState.VERIFIED for item in windows):
        return _result(schedule, arrival_at, local_arrival, "UNVERIFIED", "Opening hours are not verified.", windows, exceptions)

    covering = []
    for window in windows:
        weekday = getattr(window, "weekday", local_arrival.weekday())
        if _window_covers(
            start_time=window.start_time,
            end_time=window.end_time,
            ends_next_day=window.ends_next_day,
            weekday=weekday,
            local_arrival=local_arrival,
        ):
            covering.append(window)

    if not covering:
        return _result(schedule, arrival_at, local_arrival, "CLOSED", "Arrival falls outside the recorded opening windows.", windows, exceptions)

    cutoff_pairs = {
        (item.last_admission_time, item.service_start_cutoff)
        for item in covering
    }
    if len(cutoff_pairs) > 1:
        return _result(schedule, arrival_at, local_arrival, "CONFLICTED", "Overlapping windows contain different admission or service cutoffs.", covering, exceptions)

    last_admission, service_cutoff = next(iter(cutoff_pairs))
    local_time = local_arrival.timetz().replace(tzinfo=None)
    if last_admission and local_time > last_admission:
        return _result(schedule, arrival_at, local_arrival, "CONDITIONAL", "The site may be open, but the recorded last-admission time has passed.", covering, exceptions)
    if service_cutoff and local_time > service_cutoff:
        return _result(schedule, arrival_at, local_arrival, "CONDITIONAL", "The site may be open, but the recorded service-start cutoff has passed.", covering, exceptions)
    return _result(schedule, arrival_at, local_arrival, "OPEN", "Arrival is within a verified opening window.", covering, exceptions)


def evaluate_facility_schedule(*, schedule: FacilitySchedule, arrival_at: datetime) -> ScheduleEvaluation:
    """Evaluate activity hours without guessing when the schedule is missing or conflicted.

    Weekly windows are attributed to their local start weekday. Overnight windows
    continue into the following local day. Temporary exceptions outrank holiday
    exceptions; seasonal windows outrank recurring weekly windows.
    """
    if timezone.is_naive(arrival_at):
        raise ValidationError("arrival_at must be timezone-aware.")
    schedule = FacilitySchedule.objects.select_related("site", "source_record").get(pk=schedule.pk)
    local_arrival = arrival_at.astimezone(ZoneInfo(schedule.timezone))
    local_date = local_arrival.date()
    if schedule.status != "ACTIVE":
        return _result(schedule, arrival_at, local_arrival, "UNKNOWN", "Schedule is inactive.")
    if local_date < schedule.effective_from or (schedule.effective_until and local_date >= schedule.effective_until):
        return _result(schedule, arrival_at, local_arrival, "UNKNOWN", "No schedule version is effective on the arrival date.")
    if schedule.verification_state == VerificationState.CONFLICTED:
        return _result(schedule, arrival_at, local_arrival, "CONFLICTED", "The schedule is marked conflicted.")
    if schedule.verification_state == VerificationState.UNKNOWN:
        return _result(schedule, arrival_at, local_arrival, "UNKNOWN", "The schedule is explicitly unknown.")
    if schedule.verification_state != VerificationState.VERIFIED:
        return _result(schedule, arrival_at, local_arrival, "UNVERIFIED", "The schedule has not been verified.")

    current_exceptions = list(schedule.exceptions.filter(exception_date=local_date).order_by("scope"))
    if current_exceptions:
        temporary = [item for item in current_exceptions if item.scope == ScheduleExceptionScope.TEMPORARY]
        selected = temporary or [item for item in current_exceptions if item.scope == ScheduleExceptionScope.HOLIDAY]
        if len(selected) > 1:
            return _result(schedule, arrival_at, local_arrival, "CONFLICTED", "Multiple same-priority exceptions apply.", exceptions=selected)
        exception = selected[0]
        if exception.verification_state == VerificationState.CONFLICTED:
            return _result(schedule, arrival_at, local_arrival, "CONFLICTED", "The applicable exception is conflicted.", exceptions=selected)
        if exception.verification_state != VerificationState.VERIFIED:
            return _result(schedule, arrival_at, local_arrival, "UNVERIFIED", "The applicable exception is not verified.", exceptions=selected)
        if exception.kind == ScheduleExceptionKind.CLOSED:
            return _result(schedule, arrival_at, local_arrival, "CLOSED", exception.reason or "Closed by date-specific exception.", exceptions=selected)
        exception_window = exception
        if exception.kind == ScheduleExceptionKind.REPLACE:
            return _evaluate_windows(
                schedule=schedule, arrival_at=arrival_at, local_arrival=local_arrival,
                windows=[exception_window], exceptions=selected,
            )
        base = _active_schedule_windows(schedule=schedule, start_date=local_date)
        return _evaluate_windows(
            schedule=schedule, arrival_at=arrival_at, local_arrival=local_arrival,
            windows=[*base, exception_window], exceptions=selected,
        )

    windows = _active_schedule_windows(schedule=schedule, start_date=local_date)
    previous_overnight = _active_schedule_windows(
        schedule=schedule, start_date=local_date - timedelta(days=1), overnight_only=True,
    )
    windows = [*previous_overnight, *windows]
    return _evaluate_windows(
        schedule=schedule, arrival_at=arrival_at, local_arrival=local_arrival,
        windows=windows,
    )


def _active_schedule_windows(*, schedule, start_date, overnight_only=False):
    queryset = schedule.windows.filter(
        weekday=start_date.weekday(),
    ).filter(
        Q(window_kind=ScheduleWindowKind.RECURRING)
        | Q(
            window_kind=ScheduleWindowKind.SEASONAL,
            effective_from__lte=start_date,
            effective_until__gte=start_date,
        )
    )
    seasonal = _active_window_dates(
        queryset.filter(window_kind=ScheduleWindowKind.SEASONAL),
        start_date,
    )
    if seasonal.exists():
        queryset = seasonal
    else:
        queryset = queryset.filter(window_kind=ScheduleWindowKind.RECURRING)
    if overnight_only:
        queryset = queryset.filter(ends_next_day=True)
    return list(queryset.order_by("start_time"))


@transaction.atomic
def create_schedule_revision(
    *,
    site,
    activity_kind,
    effective_from,
    effective_until=None,
    timezone_name=None,
    verification_state=VerificationState.UNVERIFIED,
    source_record=None,
    windows=(),
):
    """Create a new immutable schedule revision and its validated local-time windows."""
    from .models import FacilitySchedule

    site = type(site).objects.select_for_update().get(pk=site.pk)
    latest = FacilitySchedule.objects.select_for_update().filter(
        site=site, activity_kind=activity_kind,
    ).order_by("-revision").first()
    if latest:
        if effective_from <= latest.effective_from:
            raise ValidationError("A new schedule revision must begin after the latest revision.")
        if latest.effective_until is None or latest.effective_until >= effective_from:
            latest.effective_until = effective_from
            latest.save(update_fields=("effective_until", "updated_at"))
    schedule = FacilitySchedule(
        site=site,
        activity_kind=activity_kind,
        timezone=timezone_name or site.timezone,
        effective_from=effective_from,
        effective_until=effective_until,
        revision=(latest.revision + 1) if latest else 1,
        verification_state=verification_state,
        source_record=source_record,
    )
    schedule.full_clean()
    schedule.save()

    created_windows = []
    for values in windows:
        window = ScheduleWindow(schedule=schedule, **values)
        window.full_clean()
        window.save()
        created_windows.append(window)
    return schedule, created_windows


@transaction.atomic
def add_schedule_exception(*, schedule, exception_date, scope, kind, **values):
    """Add a validated immutable holiday or temporary schedule exception."""
    schedule = FacilitySchedule.objects.select_for_update().get(pk=schedule.pk)
    exception = ScheduleException(
        schedule=schedule,
        exception_date=exception_date,
        scope=scope,
        kind=kind,
        **values,
    )
    exception.full_clean()
    exception.save()
    return exception


@transaction.atomic
def review_source_record(*, source_record, decision, reviewed_by, notes="", reviewed_at=None):
    """Record a source-use decision and update its current approval flag atomically."""
    if decision not in SourceApprovalDecision.values:
        raise ValidationError("Unknown source approval decision.")
    source_record = type(source_record).objects.select_for_update().get(pk=source_record.pk)
    event = SourceRecordApprovalEvent.objects.create(
        source_record=source_record,
        decision=decision,
        reviewed_by=reviewed_by,
        reviewed_at=reviewed_at or timezone.now(),
        notes=notes,
    )
    source_record.use_approved = decision == SourceApprovalDecision.APPROVED
    source_record.save(update_fields=("use_approved",))
    return event


@transaction.atomic
def start_facility_ingestion_run(*, source_record, initiated_by=None, started_at=None):
    """Create and start an ingestion run for one preserved source retrieval."""
    source_record = type(source_record).objects.select_for_update().get(pk=source_record.pk)
    run = FacilityIngestionRun.objects.create(
        source_record=source_record,
        initiated_by=initiated_by,
        state=IngestionRunState.RUNNING,
        started_at=started_at or timezone.now(),
    )
    return run


@transaction.atomic
def add_facility_ingestion_candidate(
    *,
    run,
    source_item_identifier="",
    content_sha256,
    original_payload,
    normalized_payload=None,
):
    run = FacilityIngestionRun.objects.select_for_update().get(pk=run.pk)
    if run.state != IngestionRunState.RUNNING:
        raise ValidationError("Candidates can only be added to a running ingestion run.")
    if len(content_sha256) != 64 or any(char not in "0123456789abcdefABCDEF" for char in content_sha256):
        raise ValidationError("content_sha256 must be a 64-character hexadecimal digest.")
    if not isinstance(original_payload, dict):
        raise ValidationError("The original source item payload must be a JSON object.")
    if normalized_payload is not None and not isinstance(normalized_payload, dict):
        raise ValidationError("The normalized candidate payload must be a JSON object.")
    candidate = FacilityIngestionCandidate.objects.create(
        run=run,
        source_item_identifier=source_item_identifier,
        content_sha256=content_sha256.lower(),
        original_payload=original_payload,
        normalized_payload=normalized_payload,
    )
    run.candidates_received += 1
    run.save(update_fields=("candidates_received",))
    return candidate


@transaction.atomic
def review_facility_candidate(*, candidate, new_state, reviewed_by, notes="", reviewed_at=None):
    """Append a human decision without publishing or overwriting canonical facility facts."""
    allowed = {
        FacilityCandidateState.ACCEPTED,
        FacilityCandidateState.NEEDS_INFO,
        FacilityCandidateState.REJECTED,
    }
    if new_state not in allowed:
        raise ValidationError("Candidate review must accept, reject, or request more information.")
    candidate = FacilityIngestionCandidate.objects.select_for_update().get(pk=candidate.pk)
    if candidate.state not in {FacilityCandidateState.VALIDATED, FacilityCandidateState.REVIEW_REQUIRED, FacilityCandidateState.NEEDS_INFO}:
        raise ValidationError("This candidate is not in a reviewable state.")
    previous = candidate.state
    reviewed_at = reviewed_at or timezone.now()
    event = FacilityCandidateReviewEvent.objects.create(
        candidate=candidate,
        previous_state=previous,
        new_state=new_state,
        reviewed_by=reviewed_by,
        reviewed_at=reviewed_at,
        notes=notes,
    )
    candidate.state = new_state
    candidate.reviewed_by = reviewed_by
    candidate.reviewed_at = reviewed_at
    candidate.review_notes = notes
    candidate.save(update_fields=("state", "reviewed_by", "reviewed_at", "review_notes", "updated_at"))
    run = FacilityIngestionRun.objects.select_for_update().get(pk=candidate.run_id)
    if new_state == FacilityCandidateState.ACCEPTED:
        run.candidates_accepted += 1
    elif new_state == FacilityCandidateState.REJECTED:
        run.candidates_rejected += 1
    run.save(update_fields=("candidates_accepted", "candidates_rejected"))
    return event


@transaction.atomic
def finish_facility_ingestion_run(*, run, state, finished_at=None, error_summary=""):
    if state not in {IngestionRunState.COMPLETED, IngestionRunState.PARTIAL, IngestionRunState.FAILED, IngestionRunState.CANCELLED}:
        raise ValidationError("An ingestion run must finish in a terminal state.")
    run = FacilityIngestionRun.objects.select_for_update().get(pk=run.pk)
    if run.state != IngestionRunState.RUNNING:
        raise ValidationError("Only a running ingestion run can be finished.")
    run.state = state
    run.finished_at = finished_at or timezone.now()
    run.error_summary = error_summary
    run.save(update_fields=("state", "finished_at", "error_summary"))
    return run


@transaction.atomic
def validate_facility_candidate(*, candidate, normalized_payload):
    """Validate normalized candidate fields without creating or changing a published facility."""
    candidate = FacilityIngestionCandidate.objects.select_for_update().get(pk=candidate.pk)
    if candidate.state not in {FacilityCandidateState.RECEIVED, FacilityCandidateState.NEEDS_INFO}:
        raise ValidationError("Only received or needs-information candidates can be validated.")
    if not isinstance(normalized_payload, dict):
        raise ValidationError("Normalized candidate data must be a JSON object.")

    required = (
        "facility_name", "category", "address_line_1", "locality",
        "administrative_area", "timezone",
    )
    missing = [field for field in required if not str(normalized_payload.get(field, "")).strip()]
    if missing:
        raise ValidationError({field: "This normalized field is required." for field in missing})
    if normalized_payload["category"] not in FacilityCategory.values:
        raise ValidationError({"category": "Select a supported facility category."})
    try:
        ZoneInfo(normalized_payload["timezone"])
    except (ZoneInfoNotFoundError, TypeError):
        raise ValidationError({"timezone": "Enter a valid IANA time zone."})

    latitude = normalized_payload.get("latitude")
    longitude = normalized_payload.get("longitude")
    if (latitude is None) != (longitude is None):
        raise ValidationError("Latitude and longitude must be supplied together.")
    if latitude is not None:
        try:
            latitude_value = Decimal(str(latitude))
            longitude_value = Decimal(str(longitude))
        except (InvalidOperation, TypeError, ValueError):
            raise ValidationError("Coordinates must be numeric.")
        if not Decimal("-90") <= latitude_value <= Decimal("90"):
            raise ValidationError({"latitude": "Latitude must be between -90 and 90."})
        if not Decimal("-180") <= longitude_value <= Decimal("180"):
            raise ValidationError({"longitude": "Longitude must be between -180 and 180."})

    candidate.normalized_payload = normalized_payload
    candidate.state = FacilityCandidateState.VALIDATED
    candidate.save(update_fields=("normalized_payload", "state", "updated_at"))
    return candidate
