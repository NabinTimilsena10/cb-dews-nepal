"""Functions for creating users: User.objects.create_user(...) and create_superuser(...)."""
from django.contrib.auth.base_user import BaseUserManager


class UserManager(BaseUserManager):
    def create_user(self, phone, password=None, **extra_fields):
        user = self.model(phone=phone, **extra_fields)
        user.set_password(password)  # stores a hash, never the real password
        user.full_clean()  # runs all field checks, including the phone number
        user.save(using=self._db)
        return user

    def create_superuser(self, phone, password=None, **extra_fields):
        extra_fields.update(is_staff=True, is_superuser=True, role=self.model.Role.ADMIN)
        return self.create_user(phone, password, **extra_fields)
