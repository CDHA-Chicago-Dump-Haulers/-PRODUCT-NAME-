from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .forms import ApplicationUserChangeForm, ApplicationUserCreationForm
from .models import Company, DriverProfile, DriverRoleHistory, User


@admin.register(User)
class ApplicationUserAdmin(UserAdmin):
    form = ApplicationUserChangeForm
    add_form = ApplicationUserCreationForm
    ordering = ("email",)
    list_display = ("email", "first_name", "last_name", "is_staff", "is_active")
    search_fields = ("email", "first_name", "last_name")
    list_filter = ("is_staff", "is_superuser", "is_active", "groups")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Personal information", {"fields": ("first_name", "last_name")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Important dates", {"fields": ("last_login", "date_joined")}),
    )
    add_fieldsets = (
        (None, {"classes": ("wide",), "fields": ("email", "password1", "password2", "is_staff", "is_active")}),
    )


@admin.register(Company)
class CompanyAdmin(admin.ModelAdmin):
    list_display = ("legal_name", "display_name", "is_active", "created_at")
    search_fields = ("legal_name", "display_name")
    list_filter = ("is_active",)
    readonly_fields = ("id", "created_at", "updated_at")


@admin.register(DriverProfile)
class DriverProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "operating_role", "company", "preferred_language", "updated_at")
    search_fields = ("user__email", "company__legal_name", "company__display_name")
    list_filter = ("operating_role", "preferred_language")
    readonly_fields = ("id", "user", "created_at", "updated_at")


@admin.register(DriverRoleHistory)
class DriverRoleHistoryAdmin(admin.ModelAdmin):
    list_display = ("driver_profile", "sequence_number", "operating_role", "company", "effective_at", "recorded_at")
    list_filter = ("operating_role",)
    readonly_fields = (
        "id", "driver_profile", "sequence_number", "operating_role",
        "company", "effective_at", "recorded_at", "change_reason",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
