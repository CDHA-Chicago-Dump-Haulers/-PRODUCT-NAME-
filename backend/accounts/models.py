import uuid

from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.db.models.functions import Lower

from .managers import UserManager


class User(AbstractUser):
    """Application identity; drivers' operational profiles live in domain models."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    username = None
    email = models.EmailField(max_length=254, blank=False)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = UserManager()

    class Meta:
        swappable = "AUTH_USER_MODEL"
        constraints = [
            models.UniqueConstraint(Lower("email"), name="accounts_user_email_ci_uniq"),
        ]

    def clean(self):
        super().clean()
        self.email = UserManager.normalize_email(self.email)

    def save(self, *args, **kwargs):
        self.email = UserManager.normalize_email(self.email)
        return super().save(*args, **kwargs)

    def __str__(self):
        return self.email


class OperatingRole(models.TextChoices):
    INDEPENDENT_OWNER_OPERATOR = "INDEPENDENT_OWNER_OPERATOR", "Independent owner-operator"
    COMPANY_EMPLOYED_DRIVER = "COMPANY_EMPLOYED_DRIVER", "Company-employed driver"


class PreferredLanguage(models.TextChoices):
    ENGLISH = "en", "English"
    SPANISH = "es", "Spanish"
    POLISH = "pl", "Polish"


class Company(models.Model):
    """Minimal employer identity; this model grants no access to driver data."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    legal_name = models.CharField(max_length=200)
    display_name = models.CharField(max_length=120, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("legal_name", "id")
        indexes = [
            models.Index(fields=("is_active", "legal_name"), name="acct_company_active_name_idx"),
        ]

    def __str__(self):
        return self.display_name or self.legal_name


class DriverProfile(models.Model):
    """Driver preferences and current operating relationship."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(
        "accounts.User",
        on_delete=models.PROTECT,
        related_name="driver_profile",
    )
    operating_role = models.CharField(max_length=40, choices=OperatingRole.choices)
    company = models.ForeignKey(
        Company,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="current_drivers",
    )
    preferred_language = models.CharField(
        max_length=2,
        choices=PreferredLanguage.choices,
        default=PreferredLanguage.ENGLISH,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("created_at", "id")
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(operating_role=OperatingRole.INDEPENDENT_OWNER_OPERATOR, company__isnull=True)
                    | Q(operating_role=OperatingRole.COMPANY_EMPLOYED_DRIVER, company__isnull=False)
                ),
                name="acct_driver_role_company_chk",
            ),
        ]
        indexes = [
            models.Index(fields=("operating_role", "company"), name="acct_driver_role_company_idx"),
        ]

    def clean(self):
        super().clean()
        if self.operating_role == OperatingRole.INDEPENDENT_OWNER_OPERATOR and self.company_id:
            raise ValidationError({"company": "Independent owner-operators cannot have a current employer company."})
        if self.operating_role == OperatingRole.COMPANY_EMPLOYED_DRIVER and not self.company_id:
            raise ValidationError({"company": "A company-employed driver must select a company."})

    def __str__(self):
        return f"{self.user.email} — {self.get_operating_role_display()}"


class DriverRoleHistory(models.Model):
    """Append-only record of a driver's operating role at a point in time."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    driver_profile = models.ForeignKey(
        DriverProfile,
        on_delete=models.PROTECT,
        related_name="role_history",
    )
    sequence_number = models.PositiveIntegerField()
    operating_role = models.CharField(max_length=40, choices=OperatingRole.choices)
    company = models.ForeignKey(
        Company,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="driver_role_history",
    )
    effective_at = models.DateTimeField()
    recorded_at = models.DateTimeField(auto_now_add=True)
    change_reason = models.CharField(max_length=240, blank=True)

    class Meta:
        ordering = ("driver_profile_id", "sequence_number")
        constraints = [
            models.UniqueConstraint(
                fields=("driver_profile", "sequence_number"),
                name="acct_driver_role_seq_uniq",
            ),
            models.CheckConstraint(
                condition=(
                    Q(operating_role=OperatingRole.INDEPENDENT_OWNER_OPERATOR, company__isnull=True)
                    | Q(operating_role=OperatingRole.COMPANY_EMPLOYED_DRIVER, company__isnull=False)
                ),
                name="acct_role_hist_company_chk",
            ),
        ]
        indexes = [
            models.Index(fields=("driver_profile", "effective_at"), name="acct_role_hist_time_idx"),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError("Driver role history is append-only; create a new role event instead.")
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Driver role history cannot be deleted.")

    def __str__(self):
        return f"{self.driver_profile_id} — {self.sequence_number}: {self.operating_role}"
