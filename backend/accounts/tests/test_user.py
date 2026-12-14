from django.contrib.auth import authenticate, get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase

User = get_user_model()


class UserManagerTests(TestCase):
    def test_create_user_normalizes_entire_email_address(self):
        user = User.objects.create_user("  DRIVER.Name@EXAMPLE.COM  ", "safe-test-password")

        self.assertEqual(user.email, "driver.name@example.com")
        self.assertTrue(user.check_password("safe-test-password"))
        self.assertIsNotNone(user.pk)

    def test_user_primary_key_is_uuid(self):
        user = User.objects.create_user("driver@example.com", "safe-test-password")

        self.assertEqual(user.pk.version, 4)

    def test_email_identity_is_case_insensitive_at_database_level(self):
        User.objects.create_user("driver@example.com", "safe-test-password")

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                User.objects.create_user("DRIVER@EXAMPLE.COM", "another-password")

    def test_natural_key_lookup_is_case_insensitive(self):
        created = User.objects.create_user("driver@example.com", "safe-test-password")

        found = User.objects.get_by_natural_key("DRIVER@EXAMPLE.COM")

        self.assertEqual(found.pk, created.pk)

    def test_username_field_is_email_and_username_column_is_absent(self):
        user = User.objects.create_user("driver@example.com", "safe-test-password")

        self.assertEqual(User.USERNAME_FIELD, "email")
        self.assertFalse(any(field.name == "username" for field in User._meta.get_fields()))
        self.assertEqual(str(user), "driver@example.com")

    def test_authentication_accepts_email_case_variants(self):
        User.objects.create_user("driver@example.com", "safe-test-password")

        authenticated = authenticate(
            username="DRIVER@EXAMPLE.COM",
            password="safe-test-password",
        )

        self.assertIsNotNone(authenticated)
        self.assertEqual(authenticated.email, "driver@example.com")

    def test_superuser_requires_staff_and_superuser_flags(self):
        admin_user = User.objects.create_superuser("admin@example.com", "safe-test-password")

        self.assertTrue(admin_user.is_staff)
        self.assertTrue(admin_user.is_superuser)
        self.assertTrue(admin_user.is_active)

    def test_create_user_requires_email(self):
        with self.assertRaises(ValueError):
            User.objects.create_user("", "safe-test-password")
