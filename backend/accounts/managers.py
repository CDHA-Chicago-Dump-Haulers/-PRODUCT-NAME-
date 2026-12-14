from django.contrib.auth.base_user import BaseUserManager


class UserManager(BaseUserManager):
    """Create and retrieve users using a case-insensitive email identity."""

    use_in_migrations = True

    @classmethod
    def normalize_email(cls, email):
        if not email:
            return ""
        return super().normalize_email(email).strip().lower()

    def create_user(self, email, password=None, **extra_fields):
        email = self.normalize_email(email)
        if not email:
            raise ValueError("A valid email address is required.")

        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("A superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("A superuser must have is_superuser=True.")

        return self.create_user(email, password, **extra_fields)

    def get_by_natural_key(self, email):
        return self.get(email__iexact=self.normalize_email(email))

    async def aget_by_natural_key(self, email):
        return await self.aget(email__iexact=self.normalize_email(email))
