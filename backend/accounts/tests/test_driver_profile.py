from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from accounts.models import (
    Company,
    DriverProfile,
    OperatingRole,
    PreferredLanguage,
    User,
)
from accounts.services import set_operating_role


class DriverProfileTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("driver@example.com", "safe-test-password")
        self.company = Company.objects.create(
            legal_name="Chicago Hauling LLC",
            display_name="Chicago Hauling",
        )

    def test_company_employed_driver_requires_company(self):
        with self.assertRaises(ValidationError):
            set_operating_role(user=self.user, operating_role=OperatingRole.COMPANY_EMPLOYED_DRIVER)

    def test_independent_owner_operator_cannot_have_company(self):
        with self.assertRaises(ValidationError):
            set_operating_role(
                user=self.user,
                operating_role=OperatingRole.INDEPENDENT_OWNER_OPERATOR,
                company=self.company,
            )

    def test_initial_independent_role_creates_profile_and_history(self):
        profile = set_operating_role(
            user=self.user,
            operating_role=OperatingRole.INDEPENDENT_OWNER_OPERATOR,
        )
        self.assertEqual(profile.user_id, self.user.pk)
        self.assertIsNone(profile.company_id)
        self.assertEqual(profile.preferred_language, PreferredLanguage.ENGLISH)
        self.assertEqual(profile.role_history.count(), 1)
        self.assertEqual(profile.role_history.get().sequence_number, 1)

    def test_initial_company_role_creates_profile_and_history(self):
        profile = set_operating_role(
            user=self.user,
            operating_role=OperatingRole.COMPANY_EMPLOYED_DRIVER,
            company=self.company,
        )
        history = profile.role_history.get()
        self.assertEqual(profile.company_id, self.company.pk)
        self.assertEqual(history.company_id, self.company.pk)
        self.assertEqual(history.operating_role, OperatingRole.COMPANY_EMPLOYED_DRIVER)

    def test_role_change_preserves_prior_company_history(self):
        profile = set_operating_role(
            user=self.user,
            operating_role=OperatingRole.COMPANY_EMPLOYED_DRIVER,
            company=self.company,
        )
        set_operating_role(
            user=self.user,
            operating_role=OperatingRole.INDEPENDENT_OWNER_OPERATOR,
        )
        profile.refresh_from_db()
        history = list(profile.role_history.all())
        self.assertEqual(profile.operating_role, OperatingRole.INDEPENDENT_OWNER_OPERATOR)
        self.assertIsNone(profile.company_id)
        self.assertEqual([item.sequence_number for item in history], [1, 2])
        self.assertEqual(history[0].company_id, self.company.pk)
        self.assertIsNone(history[1].company_id)

    def test_repeating_current_role_is_idempotent(self):
        profile = set_operating_role(
            user=self.user,
            operating_role=OperatingRole.COMPANY_EMPLOYED_DRIVER,
            company=self.company,
        )
        same_profile = set_operating_role(
            user=self.user,
            operating_role=OperatingRole.COMPANY_EMPLOYED_DRIVER,
            company=self.company,
        )
        self.assertEqual(profile.pk, same_profile.pk)
        self.assertEqual(profile.role_history.count(), 1)

    def test_inactive_company_cannot_be_selected(self):
        self.company.is_active = False
        self.company.save(update_fields=("is_active", "updated_at"))
        with self.assertRaises(ValidationError):
            set_operating_role(
                user=self.user,
                operating_role=OperatingRole.COMPANY_EMPLOYED_DRIVER,
                company=self.company,
            )

    def test_role_history_cannot_be_updated_or_deleted(self):
        profile = set_operating_role(
            user=self.user,
            operating_role=OperatingRole.INDEPENDENT_OWNER_OPERATOR,
        )
        event = profile.role_history.get()
        with self.assertRaises(ValidationError):
            event.save()
        with self.assertRaises(ValidationError):
            event.delete()

    def test_database_rejects_role_company_mismatch(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                DriverProfile.objects.create(
                    user=self.user,
                    operating_role=OperatingRole.COMPANY_EMPLOYED_DRIVER,
                    company=None,
                )
