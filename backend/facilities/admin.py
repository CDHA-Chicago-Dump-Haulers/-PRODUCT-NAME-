from django.contrib import admin

from .models import (
    Facility, FacilityAccessPoint, FacilityCorrection, FacilityEligibilityRule,
    FacilityMaterialOffering, FacilityOperator, FacilityOperatorAlias, FacilityService,
    FacilitySite, FacilityVerificationEvent, FacilitySchedule, ScheduleWindow, ScheduleException,
    Material, SourceRecord, SourceRecordApprovalEvent, FacilityIngestionRun,
    FacilityIngestionCandidate, FacilityCandidateReviewEvent,
)


@admin.register(SourceRecord)
class SourceRecordAdmin(admin.ModelAdmin):
    list_display = ("source_name", "source_kind", "retrieved_at", "use_approved")
    list_filter = ("source_kind", "use_approved")
    search_fields = ("source_name", "source_identifier", "content_sha256")
    readonly_fields = ("source_kind", "source_name", "source_url", "source_identifier", "retrieved_at", "source_updated_at", "content_sha256", "license_or_terms", "use_approved", "original_payload", "recorded_by", "recorded_at")

    def has_add_permission(self, request):
        return False


@admin.register(FacilityOperator)
class FacilityOperatorAdmin(admin.ModelAdmin):
    list_display = ("legal_name", "display_name", "status", "verification_state")
    list_filter = ("status", "verification_state")
    search_fields = ("legal_name", "display_name")


@admin.register(FacilityOperatorAlias)
class FacilityOperatorAliasAdmin(admin.ModelAdmin):
    list_display = ("alias", "operator", "verification_state")
    search_fields = ("alias", "normalized_alias", "operator__legal_name")


class FacilitySiteInline(admin.TabularInline):
    model = FacilitySite
    extra = 0


@admin.register(Facility)
class FacilityAdmin(admin.ModelAdmin):
    list_display = ("name", "category", "operator", "status", "verification_state")
    list_filter = ("category", "status", "verification_state")
    search_fields = ("name", "external_identifier", "operator__legal_name")
    inlines = (FacilitySiteInline,)


@admin.register(FacilitySite)
class FacilitySiteAdmin(admin.ModelAdmin):
    list_display = ("facility", "name", "locality", "administrative_area", "timezone", "verification_state")
    list_filter = ("administrative_area", "status", "verification_state")
    search_fields = ("facility__name", "address_line_1", "locality", "postal_code")


@admin.register(FacilityAccessPoint)
class FacilityAccessPointAdmin(admin.ModelAdmin):
    list_display = ("site", "kind", "name", "direction", "verification_state", "status")
    list_filter = ("kind", "direction", "verification_state")
    search_fields = ("site__facility__name", "name", "instructions")


@admin.register(FacilityService)
class FacilityServiceAdmin(admin.ModelAdmin):
    list_display = ("site", "kind", "availability", "verification_state")
    list_filter = ("kind", "availability", "verification_state")


@admin.register(Material)
class MaterialAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "category", "is_active")
    search_fields = ("name", "code", "category")


@admin.register(FacilityMaterialOffering)
class FacilityMaterialOfferingAdmin(admin.ModelAdmin):
    list_display = ("site", "material", "availability", "verification_state")
    list_filter = ("availability", "verification_state")
    search_fields = ("site__facility__name", "material__name")


@admin.register(FacilityEligibilityRule)
class FacilityEligibilityRuleAdmin(admin.ModelAdmin):
    list_display = ("site", "vehicle_category", "state", "verification_state")
    list_filter = ("state", "verification_state", "vehicle_category")


@admin.register(FacilityVerificationEvent)
class FacilityVerificationEventAdmin(admin.ModelAdmin):
    list_display = ("content_type", "object_id", "state", "reviewed_at", "reviewed_by")
    readonly_fields = ("content_type", "object_id", "state", "source_record", "reviewed_by", "reviewed_at", "notes", "recorded_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(FacilityCorrection)
class FacilityCorrectionAdmin(admin.ModelAdmin):
    list_display = ("content_type", "object_id", "state", "submitted_by", "submitted_at")
    list_filter = ("state",)
    readonly_fields = ("content_type", "object_id", "submitted_by", "proposed_changes", "evidence", "submitted_at")

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


class ScheduleWindowInline(admin.TabularInline):
    model = ScheduleWindow
    extra = 0
    can_delete = False
    readonly_fields = (
        "window_kind", "weekday", "start_time", "end_time", "ends_next_day",
        "last_admission_time", "service_start_cutoff", "effective_from",
        "effective_until", "source_record", "verification_state", "created_at",
    )

    def has_add_permission(self, request, obj=None):
        return False


class ScheduleExceptionInline(admin.TabularInline):
    model = ScheduleException
    extra = 0
    can_delete = False
    readonly_fields = (
        "exception_date", "scope", "kind", "start_time", "end_time", "ends_next_day",
        "last_admission_time", "service_start_cutoff", "reason", "source_record",
        "verification_state", "created_at",
    )

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(FacilitySchedule)
class FacilityScheduleAdmin(admin.ModelAdmin):
    list_display = ("site", "activity_kind", "timezone", "effective_from", "effective_until", "revision", "verification_state")
    list_filter = ("activity_kind", "status", "verification_state")
    inlines = (ScheduleWindowInline, ScheduleExceptionInline)

    def has_add_permission(self, request):
        return False


@admin.register(SourceRecordApprovalEvent)
class SourceRecordApprovalEventAdmin(admin.ModelAdmin):
    list_display = ("source_record", "decision", "reviewed_by", "reviewed_at")
    readonly_fields = ("source_record", "decision", "reviewed_by", "reviewed_at", "notes", "recorded_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(FacilityIngestionRun)
class FacilityIngestionRunAdmin(admin.ModelAdmin):
    list_display = ("source_record", "state", "candidates_received", "candidates_accepted", "candidates_rejected", "created_at")
    list_filter = ("state",)
    readonly_fields = (
        "source_record", "initiated_by", "state", "started_at", "finished_at",
        "candidates_received", "candidates_accepted", "candidates_rejected",
        "candidates_published", "error_summary", "created_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(FacilityIngestionCandidate)
class FacilityIngestionCandidateAdmin(admin.ModelAdmin):
    list_display = ("run", "source_item_identifier", "state", "matched_facility", "reviewed_by", "created_at")
    list_filter = ("state",)
    search_fields = ("source_item_identifier", "content_sha256")
    readonly_fields = (
        "run", "source_item_identifier", "content_sha256", "original_payload",
        "normalized_payload", "state", "matched_facility", "matched_site",
        "reviewed_by", "reviewed_at", "review_notes", "published_facility",
        "published_site", "published_at", "created_at", "updated_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(FacilityCandidateReviewEvent)
class FacilityCandidateReviewEventAdmin(admin.ModelAdmin):
    list_display = ("candidate", "previous_state", "new_state", "reviewed_by", "reviewed_at")
    readonly_fields = ("candidate", "previous_state", "new_state", "reviewed_by", "reviewed_at", "notes", "recorded_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
