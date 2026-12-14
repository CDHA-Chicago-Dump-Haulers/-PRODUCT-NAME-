from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from .models import Company, DriverProfile, DriverRoleHistory, OperatingRole


@transaction.atomic
def set_operating_role(
    *,
    user,
    operating_role,
    company=None,
    effective_at=None,
    change_reason="",
):
    """Set the current driver role and append a durable role-history event."""
    if operating_role not in OperatingRole.values:
        raise ValidationError({"operating_role": "Select a supported operating role."})

    if operating_role == OperatingRole.COMPANY_EMPLOYED_DRIVER:
        if company is None or not isinstance(company, Company) or not company.pk:
            raise ValidationError({"company": "Select the company that employs you."})
        if not company.is_active:
            raise ValidationError({"company": "This company is not currently active."})
    elif company is not None:
        raise ValidationError({"company": "Independent owner-operators cannot have a current employer company."})

    profile, created = DriverProfile.objects.get_or_create(
        user=user,
        defaults={"operating_role": operating_role, "company": company},
    )
    profile = DriverProfile.objects.select_for_update().get(pk=profile.pk)

    if created:
        DriverRoleHistory.objects.create(
            driver_profile=profile,
            sequence_number=1,
            operating_role=operating_role,
            company=company,
            effective_at=effective_at or timezone.now(),
            change_reason=(change_reason.strip() or "Initial operating role"),
        )
        return profile

    if (
        profile.operating_role == operating_role
        and profile.company_id == (company.pk if company else None)
    ):
        return profile

    latest_sequence = profile.role_history.aggregate(
        latest=Max("sequence_number")
    )["latest"] or 0

    DriverRoleHistory.objects.create(
        driver_profile=profile,
        sequence_number=latest_sequence + 1,
        operating_role=operating_role,
        company=company,
        effective_at=effective_at or timezone.now(),
        change_reason=change_reason.strip(),
    )

    profile.operating_role = operating_role
    profile.company = company
    profile.save(update_fields=("operating_role", "company", "updated_at"))
    return profile
