"""Create (or reset) the CITIZEN test account used by the web end-to-end tests (Playwright),
which check that a citizen who logs in to the dashboard is refused.

    docker compose exec -e E2E_CITIZEN_PASSWORD=<password> backend python manage.py e2e_citizen

The password is given by the caller each time (Playwright makes a new random one per run),
so it is never stored in a file. The command only touches the account named
"E2E Test Citizen (SIMULATED)": any other account with that phone number is refused.
"""
import os

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import User

CITIZEN_NAME = "E2E Test Citizen (SIMULATED)"
DEFAULT_PHONE = "9800000098"  # made-up test number, next to the e2e staff default 9800000099


def ensure_citizen_account(phone, password):
    """Return (user, created). The password is (re)set every time."""
    if not password:
        raise CommandError("Set E2E_CITIZEN_PASSWORD, e.g. docker compose exec -e E2E_CITIZEN_PASSWORD=... backend ...")
    user = User.objects.filter(phone=phone).first()
    if user is not None and (user.role != User.Role.CITIZEN or user.full_name != CITIZEN_NAME or user.is_staff):
        raise CommandError(
            f'The account with phone {phone} is not the e2e citizen test account (role {user.role}, name '
            f'"{user.full_name}"). Choose another number with --phone.'
        )
    try:
        validate_password(password, User(phone=phone, full_name=CITIZEN_NAME))
    except ValidationError as error:
        raise CommandError("Password rejected: " + " ".join(error.messages))
    if user is None:
        user = User.objects.create_user(
            phone, password, full_name=CITIZEN_NAME, role=User.Role.CITIZEN, is_test_account=True
        )
        return user, True
    user.set_password(password)
    user.is_active = True
    user.is_test_account = True
    user.save(update_fields=["password", "is_active", "is_test_account"])
    return user, False


class Command(BaseCommand):
    help = "Create or reset the CITIZEN test account for the web end-to-end tests."

    def add_arguments(self, parser):
        parser.add_argument("--phone", default=DEFAULT_PHONE, help=f"Default {DEFAULT_PHONE}.")

    def handle(self, *args, **options):
        user, created = ensure_citizen_account(options["phone"], os.environ.get("E2E_CITIZEN_PASSWORD", ""))
        self.stdout.write(f"{'Created' if created else 'Reset'} {user.full_name}: {user.phone} (CITIZEN)")
