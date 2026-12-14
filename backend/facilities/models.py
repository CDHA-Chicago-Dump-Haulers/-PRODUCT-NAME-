import uuid
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class FacilityCategory(models.TextChoices):
    AGGREGATE = "AGGREGATE", "Aggregate / stone"
    ASPHALT = "ASPHALT", "Asphalt"
    CONCRETE = "CONCRETE", "Concrete"
    LANDFILL = "LANDFILL", "Landfill"
    TRANSFER = "TRANSFER", "Transfer station"
    QUARRY = "QUARRY", "Quarry"
    OTHER = "OTHER", "Other"


class RecordStatus(models.TextChoices):
    ACTIVE = "ACTIVE", "Active"
    INACTIVE = "INACTIVE", "Inactive"
    RETIRED = "RETIRED", "Retired"


class VerificationState(models.TextChoices):
    UNVERIFIED = "UNVERIFIED", "Unverified"
    CANDIDATE = "CANDIDATE", "Candidate"
    VERIFIED = "VERIFIED", "Verified"
    CONFLICTED = "CONFLICTED", "Conflicted"
    STALE = "STALE", "Stale"
    REJECTED = "REJECTED", "Rejected"
    WITHDRAWN = "WITHDRAWN", "Withdrawn"
    UNKNOWN = "UNKNOWN", "Unknown"


class AccessPointKind(models.TextChoices):
    TRUCK_ENTRANCE = "TRUCK_ENTRANCE", "Truck entrance"
    EXIT = "EXIT", "Exit"
    SCALE = "SCALE", "Scale"
    LOADING = "LOADING", "Loading"
    UNLOADING = "UNLOADING", "Unloading"
    CHECK_IN = "CHECK_IN", "Check-in"
    OFFICE = "OFFICE", "Office"
    OTHER = "OTHER", "Other"


class AccessDirection(models.TextChoices):
    INBOUND = "INBOUND", "Inbound"
    OUTBOUND = "OUTBOUND", "Outbound"
    BOTH = "BOTH", "Both"
    UNKNOWN = "UNKNOWN", "Unknown"


class ServiceKind(models.TextChoices):
    GATE = "GATE", "Gate"
    SCALE = "SCALE", "Scale"
    LOADING = "LOADING", "Loading"
    UNLOADING = "UNLOADING", "Unloading"
    PICKUP = "PICKUP", "Pickup"
    DELIVERY = "DELIVERY", "Delivery"
    TICKETING = "TICKETING", "Ticketing"
    CHECK_IN = "CHECK_IN", "Check-in"
    OFFICE = "OFFICE", "Office"


class AvailabilityState(models.TextChoices):
    CONFIRMED = "CONFIRMED", "Confirmed"
    REPORTED = "REPORTED", "Reported"
    TEMPORARILY_UNAVAILABLE = "TEMPORARILY_UNAVAILABLE", "Temporarily unavailable"
    UNKNOWN = "UNKNOWN", "Unknown"
    HISTORICAL = "HISTORICAL", "Historical"
    NOT_OFFERED = "NOT_OFFERED", "Not offered"


class EligibilityState(models.TextChoices):
    ELIGIBLE = "ELIGIBLE", "Eligible"
    INELIGIBLE = "INELIGIBLE", "Ineligible"
    CONDITIONAL = "CONDITIONAL", "Conditional"
    UNKNOWN = "UNKNOWN", "Unknown"


class CorrectionState(models.TextChoices):
    SUBMITTED = "SUBMITTED", "Submitted"
    UNDER_REVIEW = "UNDER_REVIEW", "Under review"
    ACCEPTED = "ACCEPTED", "Accepted"
    REJECTED = "REJECTED", "Rejected"
    WITHDRAWN = "WITHDRAWN", "Withdrawn"


class SourceRecord(models.Model):
    """Preserved provenance for a published fact or candidate record."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    source_kind = models.CharField(max_length=24)
    source_name = models.CharField(max_length=160)
    source_url = models.URLField(max_length=1000, blank=True)
    source_identifier = models.CharField(max_length=160, blank=True)
    retrieved_at = models.DateTimeField()
    source_updated_at = models.DateTimeField(null=True, blank=True)
    content_sha256 = models.CharField(max_length=64, blank=True)
    license_or_terms = models.CharField(max_length=500, blank=True)
    use_approved = models.BooleanField(default=False)
    original_payload = models.JSONField(null=True, blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
        null=True, blank=True, related_name="facility_source_records",
    )
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-retrieved_at", "id")
        indexes = [
            models.Index(fields=("source_kind", "retrieved_at"), name="fac_source_kind_time_idx"),
            models.Index(fields=("content_sha256",), name="fac_source_hash_idx"),
        ]

    def __str__(self):
        return f"{self.source_name} — {self.retrieved_at:%Y-%m-%d}"


class FacilityOperator(models.Model):
    """Organization responsible for one or more facilities; not a driver employer grant."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    legal_name = models.CharField(max_length=200)
    display_name = models.CharField(max_length=160, blank=True)
    status = models.CharField(max_length=12, choices=RecordStatus.choices, default=RecordStatus.ACTIVE)
    source_record = models.ForeignKey(SourceRecord, on_delete=models.PROTECT, null=True, blank=True, related_name="operators")
    verification_state = models.CharField(max_length=12, choices=VerificationState.choices, default=VerificationState.UNVERIFIED)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("legal_name", "id")
        indexes = [models.Index(fields=("status", "legal_name"), name="fac_operator_status_idx")]

    def __str__(self):
        return self.display_name or self.legal_name


class FacilityOperatorAlias(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    operator = models.ForeignKey(FacilityOperator, on_delete=models.PROTECT, related_name="aliases")
    alias = models.CharField(max_length=200)
    normalized_alias = models.CharField(max_length=200)
    source_record = models.ForeignKey(SourceRecord, on_delete=models.PROTECT, null=True, blank=True, related_name="operator_aliases")
    verification_state = models.CharField(max_length=12, choices=VerificationState.choices, default=VerificationState.UNVERIFIED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("normalized_alias", "id")
        constraints = [
            models.UniqueConstraint(fields=("operator", "normalized_alias"), name="fac_operator_alias_uniq"),
        ]
        indexes = [models.Index(fields=("normalized_alias",), name="fac_operator_alias_lookup_idx")]

    def save(self, *args, **kwargs):
        self.normalized_alias = " ".join(self.alias.casefold().split())
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.alias


class Facility(models.Model):
    """Stable facility identity; physical sites and truck entrances are separate records."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    operator = models.ForeignKey(FacilityOperator, on_delete=models.PROTECT, null=True, blank=True, related_name="facilities")
    name = models.CharField(max_length=200)
    category = models.CharField(max_length=16, choices=FacilityCategory.choices)
    external_identifier = models.CharField(max_length=160, blank=True)
    status = models.CharField(max_length=12, choices=RecordStatus.choices, default=RecordStatus.ACTIVE)
    source_record = models.ForeignKey(SourceRecord, on_delete=models.PROTECT, null=True, blank=True, related_name="facilities")
    verification_state = models.CharField(max_length=12, choices=VerificationState.choices, default=VerificationState.UNVERIFIED)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name", "id")
        constraints = [
            models.UniqueConstraint(
                fields=("operator", "external_identifier"),
                condition=~Q(external_identifier=""),
                name="fac_operator_external_id_uniq",
            ),
        ]
        indexes = [
            models.Index(fields=("category", "status"), name="fac_category_status_idx"),
            models.Index(fields=("name",), name="fac_name_lookup_idx"),
        ]

    def __str__(self):
        return self.name


class FacilitySite(models.Model):
    """A physical operating location with its own address, coordinates and local time zone."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, related_name="sites")
    name = models.CharField(max_length=160, blank=True)
    address_line_1 = models.CharField(max_length=200)
    address_line_2 = models.CharField(max_length=200, blank=True)
    locality = models.CharField(max_length=100)
    administrative_area = models.CharField(max_length=100)
    postal_code = models.CharField(max_length=20, blank=True)
    country_code = models.CharField(max_length=2, default="US")
    timezone = models.CharField(max_length=64)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    status = models.CharField(max_length=12, choices=RecordStatus.choices, default=RecordStatus.ACTIVE)
    source_record = models.ForeignKey(SourceRecord, on_delete=models.PROTECT, null=True, blank=True, related_name="sites")
    verification_state = models.CharField(max_length=12, choices=VerificationState.choices, default=VerificationState.UNVERIFIED)
    effective_from = models.DateTimeField(null=True, blank=True)
    effective_until = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("facility_id", "locality", "id")
        constraints = [
            models.CheckConstraint(
                condition=(Q(latitude__isnull=True, longitude__isnull=True) | Q(latitude__isnull=False, longitude__isnull=False)),
                name="fac_site_coord_pair_chk",
            ),
            models.CheckConstraint(
                condition=Q(latitude__isnull=True) | Q(latitude__gte=-90, latitude__lte=90),
                name="fac_site_latitude_chk",
            ),
            models.CheckConstraint(
                condition=Q(longitude__isnull=True) | Q(longitude__gte=-180, longitude__lte=180),
                name="fac_site_longitude_chk",
            ),
            models.CheckConstraint(
                condition=Q(effective_until__isnull=True) | Q(effective_from__isnull=True) | Q(effective_until__gt=models.F("effective_from")),
                name="fac_site_effective_period_chk",
            ),
        ]
        indexes = [
            models.Index(fields=("facility", "status"), name="fac_site_fac_status_idx"),
            models.Index(fields=("locality", "administrative_area"), name="fac_site_area_idx"),
        ]

    def clean(self):
        super().clean()
        try:
            ZoneInfo(self.timezone)
        except (ZoneInfoNotFoundError, TypeError):
            raise ValidationError({"timezone": "Enter a valid IANA time zone."})

    def __str__(self):
        return self.name or f"{self.facility.name} — {self.locality}"


class FacilityAccessPoint(models.Model):
    """A separately located truck entrance, exit, scale or work-area access point."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    site = models.ForeignKey(FacilitySite, on_delete=models.PROTECT, related_name="access_points")
    kind = models.CharField(max_length=16, choices=AccessPointKind.choices)
    name = models.CharField(max_length=160, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    direction = models.CharField(max_length=8, choices=AccessDirection.choices, default=AccessDirection.UNKNOWN)
    instructions = models.TextField(blank=True)
    restrictions = models.TextField(blank=True)
    status = models.CharField(max_length=12, choices=RecordStatus.choices, default=RecordStatus.ACTIVE)
    source_record = models.ForeignKey(SourceRecord, on_delete=models.PROTECT, null=True, blank=True, related_name="access_points")
    verification_state = models.CharField(max_length=12, choices=VerificationState.choices, default=VerificationState.UNVERIFIED)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("site_id", "kind", "id")
        constraints = [
            models.CheckConstraint(
                condition=(Q(latitude__isnull=True, longitude__isnull=True) | Q(latitude__isnull=False, longitude__isnull=False)),
                name="fac_access_coord_pair_chk",
            ),
            models.CheckConstraint(
                condition=Q(latitude__isnull=True) | Q(latitude__gte=-90, latitude__lte=90),
                name="fac_access_latitude_chk",
            ),
            models.CheckConstraint(
                condition=Q(longitude__isnull=True) | Q(longitude__gte=-180, longitude__lte=180),
                name="fac_access_longitude_chk",
            ),
        ]
        indexes = [
            models.Index(fields=("site", "kind", "status"), name="fac_access_site_kind_idx"),
        ]

    def __str__(self):
        return self.name or f"{self.get_kind_display()} — {self.site}"


class FacilityService(models.Model):
    """An activity offered at a particular site; schedule is modelled separately."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    site = models.ForeignKey(FacilitySite, on_delete=models.PROTECT, related_name="services")
    kind = models.CharField(max_length=12, choices=ServiceKind.choices)
    name = models.CharField(max_length=160, blank=True)
    description = models.TextField(blank=True)
    availability = models.CharField(max_length=24, choices=AvailabilityState.choices, default=AvailabilityState.UNKNOWN)
    effective_from = models.DateTimeField(null=True, blank=True)
    effective_until = models.DateTimeField(null=True, blank=True)
    source_record = models.ForeignKey(SourceRecord, on_delete=models.PROTECT, null=True, blank=True, related_name="services")
    verification_state = models.CharField(max_length=12, choices=VerificationState.choices, default=VerificationState.UNVERIFIED)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("site_id", "kind", "name", "id")
        constraints = [
            models.CheckConstraint(
                condition=Q(effective_until__isnull=True) | Q(effective_from__isnull=True) | Q(effective_until__gt=models.F("effective_from")),
                name="fac_service_effective_period_chk",
            ),
        ]
        indexes = [
            models.Index(fields=("site", "kind", "availability"), name="fac_service_site_kind_idx"),
        ]

    def __str__(self):
        return self.name or f"{self.site} — {self.get_kind_display()}"


class Material(models.Model):
    """Canonical material vocabulary, independent of any one facility's inventory."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.SlugField(max_length=80, unique=True)
    name = models.CharField(max_length=160)
    category = models.CharField(max_length=80, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("name", "id")

    def __str__(self):
        return self.name


class FacilityMaterialOffering(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    site = models.ForeignKey(FacilitySite, on_delete=models.PROTECT, related_name="material_offerings")
    material = models.ForeignKey(Material, on_delete=models.PROTECT, related_name="facility_offerings")
    availability = models.CharField(max_length=24, choices=AvailabilityState.choices, default=AvailabilityState.UNKNOWN)
    notes = models.CharField(max_length=500, blank=True)
    effective_from = models.DateTimeField(null=True, blank=True)
    effective_until = models.DateTimeField(null=True, blank=True)
    source_record = models.ForeignKey(SourceRecord, on_delete=models.PROTECT, null=True, blank=True, related_name="material_offerings")
    verification_state = models.CharField(max_length=12, choices=VerificationState.choices, default=VerificationState.UNVERIFIED)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("site_id", "material__name", "id")
        constraints = [
            models.UniqueConstraint(fields=("site", "material", "effective_from"), name="fac_material_site_period_uniq"),
            models.CheckConstraint(
                condition=Q(effective_until__isnull=True) | Q(effective_from__isnull=True) | Q(effective_until__gt=models.F("effective_from")),
                name="fac_material_effective_period_chk",
            ),
        ]
        indexes = [
            models.Index(fields=("site", "availability"), name="fac_material_site_avail_idx"),
        ]

    def __str__(self):
        return f"{self.site} — {self.material.name}"


class FacilityEligibilityRule(models.Model):
    """Explicit site eligibility limits; missing values mean unknown, never unlimited."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    site = models.ForeignKey(FacilitySite, on_delete=models.PROTECT, related_name="eligibility_rules")
    vehicle_category = models.CharField(max_length=24, blank=True)
    state = models.CharField(max_length=12, choices=EligibilityState.choices, default=EligibilityState.UNKNOWN)
    maximum_length_mm = models.PositiveIntegerField(null=True, blank=True)
    maximum_width_mm = models.PositiveIntegerField(null=True, blank=True)
    maximum_height_mm = models.PositiveIntegerField(null=True, blank=True)
    maximum_gross_weight_kg = models.PositiveIntegerField(null=True, blank=True)
    maximum_axle_count = models.PositiveSmallIntegerField(null=True, blank=True)
    minimum_axle_count = models.PositiveSmallIntegerField(null=True, blank=True)
    conditions = models.TextField(blank=True)
    effective_from = models.DateTimeField(null=True, blank=True)
    effective_until = models.DateTimeField(null=True, blank=True)
    source_record = models.ForeignKey(SourceRecord, on_delete=models.PROTECT, null=True, blank=True, related_name="eligibility_rules")
    verification_state = models.CharField(max_length=12, choices=VerificationState.choices, default=VerificationState.UNVERIFIED)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("site_id", "vehicle_category", "id")
        constraints = [
            models.CheckConstraint(
                condition=Q(effective_until__isnull=True) | Q(effective_from__isnull=True) | Q(effective_until__gt=models.F("effective_from")),
                name="fac_eligibility_period_chk",
            ),
            models.CheckConstraint(
                condition=Q(maximum_axle_count__isnull=True) | Q(minimum_axle_count__isnull=True) | Q(maximum_axle_count__gte=models.F("minimum_axle_count")),
                name="fac_eligibility_axles_chk",
            ),
        ]
        indexes = [
            models.Index(fields=("site", "vehicle_category", "state"), name="fac_eligibility_site_idx"),
        ]

    def __str__(self):
        return f"{self.site} — {self.vehicle_category or 'all vehicles'}"


class FacilityVerificationEvent(models.Model):
    """Append-only review event for a facility-domain fact."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    content_type = models.ForeignKey(ContentType, on_delete=models.PROTECT)
    object_id = models.UUIDField()
    subject = GenericForeignKey("content_type", "object_id")
    state = models.CharField(max_length=12, choices=VerificationState.choices)
    source_record = models.ForeignKey(SourceRecord, on_delete=models.PROTECT, null=True, blank=True, related_name="verification_events")
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="facility_verification_events")
    reviewed_at = models.DateTimeField()
    notes = models.CharField(max_length=500, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-reviewed_at", "id")
        indexes = [
            models.Index(fields=("content_type", "object_id", "reviewed_at"), name="fac_verify_subject_idx"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Verification events are append-only; record a new review event.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Verification events cannot be deleted.")


class FacilityCorrection(models.Model):
    """Driver/staff-proposed correction; never directly overwrites canonical facts."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    content_type = models.ForeignKey(ContentType, on_delete=models.PROTECT)
    object_id = models.UUIDField()
    subject = GenericForeignKey("content_type", "object_id")
    submitted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="facility_corrections")
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="reviewed_facility_corrections")
    state = models.CharField(max_length=16, choices=CorrectionState.choices, default=CorrectionState.SUBMITTED)
    proposed_changes = models.JSONField()
    evidence = models.JSONField(null=True, blank=True)
    review_notes = models.CharField(max_length=500, blank=True)
    submitted_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ("-submitted_at", "id")
        indexes = [
            models.Index(fields=("content_type", "object_id", "state"), name="fac_correction_subject_idx"),
            models.Index(fields=("state", "submitted_at"), name="fac_correction_state_idx"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Corrections are immutable submissions; record a review decision separately.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Correction submissions cannot be deleted.")


class ScheduleWindowKind(models.TextChoices):
    RECURRING = "RECURRING", "Recurring weekly"
    SEASONAL = "SEASONAL", "Seasonal"


class ScheduleExceptionScope(models.TextChoices):
    HOLIDAY = "HOLIDAY", "Holiday"
    TEMPORARY = "TEMPORARY", "Temporary"


class ScheduleExceptionKind(models.TextChoices):
    CLOSED = "CLOSED", "Closed"
    REPLACE = "REPLACE", "Replace normal hours"
    ADDITIONAL = "ADDITIONAL", "Additional hours"


class FacilitySchedule(models.Model):
    """One versioned activity schedule for a site, evaluated in its IANA time zone."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    site = models.ForeignKey(FacilitySite, on_delete=models.PROTECT, related_name="schedules")
    activity_kind = models.CharField(max_length=12, choices=ServiceKind.choices)
    timezone = models.CharField(max_length=64)
    effective_from = models.DateField()
    effective_until = models.DateField(null=True, blank=True)
    revision = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=12, choices=RecordStatus.choices, default=RecordStatus.ACTIVE)
    verification_state = models.CharField(max_length=12, choices=VerificationState.choices, default=VerificationState.UNVERIFIED)
    source_record = models.ForeignKey(SourceRecord, on_delete=models.PROTECT, null=True, blank=True, related_name="schedules")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("site_id", "activity_kind", "-revision")
        constraints = [
            models.UniqueConstraint(fields=("site", "activity_kind", "revision"), name="fac_schedule_revision_uniq"),
            models.CheckConstraint(
                condition=Q(effective_until__isnull=True) | Q(effective_until__gt=models.F("effective_from")),
                name="fac_schedule_effective_period_chk",
            ),
        ]
        indexes = [
            models.Index(fields=("site", "activity_kind", "status"), name="fac_schedule_site_kind_idx"),
        ]

    def clean(self):
        super().clean()
        try:
            ZoneInfo(self.timezone)
        except (ZoneInfoNotFoundError, TypeError):
            raise ValidationError({"timezone": "Enter a valid IANA time zone."})
        if self.site_id and self.timezone != self.site.timezone:
            raise ValidationError({"timezone": "A schedule must use the site's recorded time zone."})

    def save(self, *args, **kwargs):
        if not self._state.adding:
            previous = type(self).objects.get(pk=self.pk)
            mutable = {"status", "verification_state", "effective_until", "updated_at"}
            for field in self._meta.concrete_fields:
                if field.name not in mutable and getattr(self, field.attname) != getattr(previous, field.attname):
                    raise ValidationError("Schedule content is versioned; create a new schedule revision.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Facility schedules are retained as historical records.")

    def __str__(self):
        return f"{self.site} — {self.get_activity_kind_display()} r{self.revision}"


class ScheduleWindow(models.Model):
    """Recurring or seasonal local-time window; weekday identifies its start day."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    schedule = models.ForeignKey(FacilitySchedule, on_delete=models.PROTECT, related_name="windows")
    window_kind = models.CharField(max_length=12, choices=ScheduleWindowKind.choices, default=ScheduleWindowKind.RECURRING)
    weekday = models.PositiveSmallIntegerField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    ends_next_day = models.BooleanField(default=False)
    last_admission_time = models.TimeField(null=True, blank=True)
    service_start_cutoff = models.TimeField(null=True, blank=True)
    effective_from = models.DateField(null=True, blank=True)
    effective_until = models.DateField(null=True, blank=True)
    source_record = models.ForeignKey(SourceRecord, on_delete=models.PROTECT, null=True, blank=True, related_name="schedule_windows")
    verification_state = models.CharField(max_length=12, choices=VerificationState.choices, default=VerificationState.UNVERIFIED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("schedule_id", "weekday", "start_time", "id")
        constraints = [
            models.CheckConstraint(condition=Q(weekday__gte=0, weekday__lte=6), name="fac_window_weekday_chk"),
            models.CheckConstraint(
                condition=Q(effective_until__isnull=True) | Q(effective_from__isnull=True) | Q(effective_until__gte=models.F("effective_from")),
                name="fac_window_effective_period_chk",
            ),
        ]
        indexes = [
            models.Index(fields=("schedule", "window_kind", "weekday"), name="fac_window_schedule_day_idx"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            previous = type(self).objects.get(pk=self.pk)
            for field in self._meta.concrete_fields:
                if field.name != "verification_state" and getattr(self, field.attname) != getattr(previous, field.attname):
                    raise ValidationError("Schedule windows are immutable; create a new schedule revision.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Schedule windows cannot be deleted.")

    def clean(self):
        super().clean()
        if self.window_kind == ScheduleWindowKind.SEASONAL and (not self.effective_from or not self.effective_until):
            raise ValidationError("Seasonal windows require both effective dates.")
        if self.ends_next_day and self.end_time >= self.start_time:
            raise ValidationError({"end_time": "An overnight window must end earlier than it starts."})
        if not self.ends_next_day and self.end_time <= self.start_time:
            raise ValidationError({"end_time": "A same-day window must end after it starts."})
        if self.effective_from and self.effective_until and self.effective_until < self.effective_from:
            raise ValidationError({"effective_until": "The seasonal window end must not precede its start."})


class ScheduleException(models.Model):
    """Date-specific holiday or temporary override; temporary exceptions take precedence."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    schedule = models.ForeignKey(FacilitySchedule, on_delete=models.PROTECT, related_name="exceptions")
    exception_date = models.DateField()
    scope = models.CharField(max_length=12, choices=ScheduleExceptionScope.choices)
    kind = models.CharField(max_length=12, choices=ScheduleExceptionKind.choices)
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    ends_next_day = models.BooleanField(default=False)
    last_admission_time = models.TimeField(null=True, blank=True)
    service_start_cutoff = models.TimeField(null=True, blank=True)
    reason = models.CharField(max_length=240, blank=True)
    source_record = models.ForeignKey(SourceRecord, on_delete=models.PROTECT, null=True, blank=True, related_name="schedule_exceptions")
    verification_state = models.CharField(max_length=12, choices=VerificationState.choices, default=VerificationState.UNVERIFIED)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("schedule_id", "exception_date", "scope")
        constraints = [
            models.UniqueConstraint(fields=("schedule", "exception_date", "scope"), name="fac_schedule_exception_uniq"),
        ]
        indexes = [
            models.Index(fields=("schedule", "exception_date", "scope"), name="fac_schedule_exception_idx"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            previous = type(self).objects.get(pk=self.pk)
            for field in self._meta.concrete_fields:
                if field.name != "verification_state" and getattr(self, field.attname) != getattr(previous, field.attname):
                    raise ValidationError("Schedule exceptions are immutable; submit a new exception.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Schedule exceptions cannot be deleted.")

    def clean(self):
        super().clean()
        if self.kind == ScheduleExceptionKind.CLOSED:
            if self.start_time is not None or self.end_time is not None:
                raise ValidationError("A closed exception must not contain an opening window.")
        elif self.start_time is None or self.end_time is None:
            raise ValidationError("An override or additional-hours exception requires start and end times.")
        elif self.ends_next_day and self.end_time >= self.start_time:
            raise ValidationError({"end_time": "An overnight exception must end earlier than it starts."})
        elif not self.ends_next_day and self.end_time <= self.start_time:
            raise ValidationError({"end_time": "A same-day exception must end after it starts."})


class SourceApprovalDecision(models.TextChoices):
    APPROVED = "APPROVED", "Approved for use"
    REJECTED = "REJECTED", "Rejected"
    REVOKED = "REVOKED", "Approval revoked"


class SourceRecordApprovalEvent(models.Model):
    """Append-only audit of whether a source may be used for facility publication."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    source_record = models.ForeignKey(SourceRecord, on_delete=models.PROTECT, related_name="approval_events")
    decision = models.CharField(max_length=12, choices=SourceApprovalDecision.choices)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="facility_source_approvals")
    reviewed_at = models.DateTimeField()
    notes = models.CharField(max_length=500, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("source_record_id", "-reviewed_at", "id")
        indexes = [
            models.Index(fields=("source_record", "reviewed_at"), name="fac_source_approval_idx"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Source approval events are append-only.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Source approval events cannot be deleted.")


class IngestionRunState(models.TextChoices):
    QUEUED = "QUEUED", "Queued"
    RUNNING = "RUNNING", "Running"
    COMPLETED = "COMPLETED", "Completed"
    PARTIAL = "PARTIAL", "Completed with errors"
    FAILED = "FAILED", "Failed"
    CANCELLED = "CANCELLED", "Cancelled"


class FacilityCandidateState(models.TextChoices):
    RECEIVED = "RECEIVED", "Received"
    VALIDATED = "VALIDATED", "Validated"
    REVIEW_REQUIRED = "REVIEW_REQUIRED", "Review required"
    ACCEPTED = "ACCEPTED", "Accepted"
    NEEDS_INFO = "NEEDS_INFO", "Needs more information"
    REJECTED = "REJECTED", "Rejected"
    PUBLISHED = "PUBLISHED", "Published"
    FAILED = "FAILED", "Failed"


class FacilityIngestionRun(models.Model):
    """One source retrieval/import execution; source-specific ingestion stays outside the domain."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    source_record = models.ForeignKey(SourceRecord, on_delete=models.PROTECT, related_name="ingestion_runs")
    initiated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="facility_ingestion_runs")
    state = models.CharField(max_length=12, choices=IngestionRunState.choices, default=IngestionRunState.QUEUED)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    candidates_received = models.PositiveIntegerField(default=0)
    candidates_accepted = models.PositiveIntegerField(default=0)
    candidates_rejected = models.PositiveIntegerField(default=0)
    candidates_published = models.PositiveIntegerField(default=0)
    error_summary = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "id")
        indexes = [
            models.Index(fields=("source_record", "state"), name="fac_ingest_source_state_idx"),
            models.Index(fields=("state", "created_at"), name="fac_ingest_state_time_idx"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(finished_at__isnull=True) | Q(started_at__isnull=False, finished_at__gte=models.F("started_at")),
                name="fac_ingest_run_period_chk",
            ),
        ]


class FacilityIngestionCandidate(models.Model):
    """Unpublished source candidate, kept separate from canonical facility facts."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    run = models.ForeignKey(FacilityIngestionRun, on_delete=models.PROTECT, related_name="candidates")
    source_item_identifier = models.CharField(max_length=160, blank=True)
    content_sha256 = models.CharField(max_length=64)
    original_payload = models.JSONField()
    normalized_payload = models.JSONField(null=True, blank=True)
    state = models.CharField(max_length=16, choices=FacilityCandidateState.choices, default=FacilityCandidateState.RECEIVED)
    matched_facility = models.ForeignKey(Facility, on_delete=models.PROTECT, null=True, blank=True, related_name="ingestion_candidates")
    matched_site = models.ForeignKey(FacilitySite, on_delete=models.PROTECT, null=True, blank=True, related_name="ingestion_candidates")
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="reviewed_facility_candidates")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_notes = models.CharField(max_length=500, blank=True)
    published_facility = models.ForeignKey(Facility, on_delete=models.PROTECT, null=True, blank=True, related_name="published_ingestion_candidates")
    published_site = models.ForeignKey(FacilitySite, on_delete=models.PROTECT, null=True, blank=True, related_name="published_ingestion_candidates")
    published_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("run_id", "created_at", "id")
        constraints = [
            models.UniqueConstraint(
                fields=("run", "source_item_identifier"),
                condition=~Q(source_item_identifier=""),
                name="fac_ingest_candidate_item_uniq",
            ),
        ]
        indexes = [
            models.Index(fields=("run", "state"), name="fac_candidate_run_state_idx"),
            models.Index(fields=("state", "created_at"), name="fac_candidate_state_time_idx"),
            models.Index(fields=("content_sha256",), name="fac_candidate_hash_idx"),
        ]

    def clean(self):
        super().clean()
        if self.matched_site_id and self.matched_facility_id:
            if self.matched_site.facility_id != self.matched_facility_id:
                raise ValidationError({"matched_site": "The matched site must belong to the matched facility."})
        if self.published_site_id and self.published_facility_id:
            if self.published_site.facility_id != self.published_facility_id:
                raise ValidationError({"published_site": "The published site must belong to the published facility."})


class FacilityCandidateReviewEvent(models.Model):
    """Append-only record of a human decision on an imported candidate."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    candidate = models.ForeignKey(FacilityIngestionCandidate, on_delete=models.PROTECT, related_name="review_events")
    previous_state = models.CharField(max_length=16, choices=FacilityCandidateState.choices)
    new_state = models.CharField(max_length=16, choices=FacilityCandidateState.choices)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="facility_candidate_review_events")
    reviewed_at = models.DateTimeField()
    notes = models.CharField(max_length=500, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("candidate_id", "reviewed_at", "id")
        indexes = [
            models.Index(fields=("candidate", "reviewed_at"), name="fac_candidate_review_idx"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Candidate review events are append-only.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Candidate review events cannot be deleted.")
