from django.contrib import admin

from .models import (
    AxleAssembly,
    AxlePosition,
    CombinationTrailer,
    DriverVehicleAssignment,
    Trailer,
    TrailerAccessGrant,
    Vehicle,
    VehicleAccessGrant,
    VehicleCombination,
    VehicleConfigurationSnapshot,
)


class AxlePositionInline(admin.TabularInline):
    model = AxlePosition
    extra = 0


@admin.register(Vehicle)
class VehicleAdmin(admin.ModelAdmin):
    list_display = ("unit_number", "category", "manufacturer", "model_name", "status")
    list_filter = ("category", "status")
    search_fields = ("unit_number", "vin", "manufacturer", "model_name")


@admin.register(Trailer)
class TrailerAdmin(admin.ModelAdmin):
    list_display = ("unit_number", "category", "manufacturer", "status")
    list_filter = ("category", "status")
    search_fields = ("unit_number", "vin", "manufacturer", "model_name")


@admin.register(AxleAssembly)
class AxleAssemblyAdmin(admin.ModelAdmin):
    list_display = ("__str__", "vehicle", "trailer", "group_kind", "axle_count", "position_sequence")
    inlines = (AxlePositionInline,)


class CombinationTrailerInline(admin.TabularInline):
    model = CombinationTrailer
    extra = 0


@admin.register(TrailerAccessGrant)
class TrailerAccessGrantAdmin(admin.ModelAdmin):
    list_display = ("trailer", "user", "authorization_type", "can_operate", "valid_from", "valid_until")
    list_filter = ("authorization_type", "can_operate")


@admin.register(VehicleCombination)
class VehicleCombinationAdmin(admin.ModelAdmin):
    list_display = ("name", "vehicle", "status", "is_default")
    inlines = (CombinationTrailerInline,)


@admin.register(VehicleAccessGrant)
class VehicleAccessGrantAdmin(admin.ModelAdmin):
    list_display = ("vehicle", "user", "authorization_type", "can_operate", "valid_from", "valid_until")
    list_filter = ("authorization_type", "can_operate")


@admin.register(VehicleConfigurationSnapshot)
class VehicleConfigurationSnapshotAdmin(admin.ModelAdmin):
    list_display = ("combination", "revision", "captured_at", "source")
    readonly_fields = ("combination", "revision", "captured_at", "configuration", "sha256", "source")
    def has_add_permission(self, request):
        return False
    def has_change_permission(self, request, obj=None):
        return False
    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(DriverVehicleAssignment)
class DriverVehicleAssignmentAdmin(admin.ModelAdmin):
    list_display = ("driver", "combination", "snapshot", "started_at", "ended_at")
    list_filter = ("assignment_source",)
    readonly_fields = ("driver", "combination", "snapshot", "started_at", "ended_at", "assignment_source", "recorded_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
