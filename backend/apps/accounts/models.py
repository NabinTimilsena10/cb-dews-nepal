from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.translation import gettext_lazy as _

from .fields import PhoneField
from .managers import UserManager


class User(AbstractUser):
    """A person with an account. They log in with their phone number."""

    class Role(models.TextChoices):
        CITIZEN = "CITIZEN", _("Citizen")
        COORDINATOR = "COORDINATOR", _("Ward coordinator")
        AUTHORITY = "AUTHORITY", _("Municipal authority")
        ADMIN = "ADMIN", _("Administrator")

    class Language(models.TextChoices):
        NEPALI = "ne", _("Nepali")
        ENGLISH = "en", _("English")

    # Remove AbstractUser fields that ours replace.
    username = None
    first_name = None
    last_name = None
    date_joined = None  # replaced by created_at

    # max_length leaves room to type "+977 980-0000000"; only 10 digits are stored.
    phone = PhoneField(
        _("phone number"),
        max_length=20,
        unique=True,
        error_messages={"unique": _("A user with this phone number already exists.")},
    )
    full_name = models.CharField(_("full name"), max_length=150)
    # True only for the automated end-to-end test accounts (e2e_check, Playwright). Alerts they
    # create are shown as "Test run" in the dashboard, and purge_e2e_data can remove them.
    is_test_account = models.BooleanField(
        _("automated test account"), default=False,
        help_text=_("Set by the e2e test commands. Never set this on a real person's account."),
    )
    role = models.CharField(_("role"), max_length=20, choices=Role, default=Role.CITIZEN)
    preferred_language = models.CharField(
        _("preferred language"), max_length=2, choices=Language, default=Language.NEPALI
    )
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)
    # Inherited from AbstractUser: password, email (optional), is_active, is_staff,
    # is_superuser, last_login, groups and user_permissions.

    USERNAME_FIELD = "phone"
    REQUIRED_FIELDS = ["full_name"]  # extra questions asked by createsuperuser

    objects = UserManager()

    def __str__(self):
        return f"{self.full_name} ({self.phone})"

    # AbstractUser builds these from first_name and last_name, which we removed.
    def get_full_name(self):
        return self.full_name

    def get_short_name(self):
        return self.full_name
