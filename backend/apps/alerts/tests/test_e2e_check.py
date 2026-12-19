"""The safety rules of the e2e_check command's test staff account.

The live chain itself is checked by running the command against the running system.
All phone numbers and passwords here are made up (SIMULATED)."""
import pytest
from django.core.management import CommandError

from apps.accounts.models import User
from apps.alerts.management.commands.e2e_check import STAFF_NAME, ensure_staff_account

pytestmark = pytest.mark.django_db

PHONE, PASSWORD = "9800000099", "Xq7-long-test-pass-31"


def test_creates_the_authority_test_account_when_missing():
    user, created = ensure_staff_account(PHONE, PASSWORD)
    assert created
    assert (user.role, user.full_name, user.is_superuser) == ("AUTHORITY", STAFF_NAME, False)
    assert user.is_test_account
    assert user.check_password(PASSWORD)


def test_reuses_the_existing_test_account():
    first, _ = ensure_staff_account(PHONE, PASSWORD)
    second, created = ensure_staff_account(PHONE, PASSWORD)
    assert second == first and not created
    assert User.objects.count() == 1


def test_flags_a_test_account_made_before_the_flag_existed():
    User.objects.create_user(PHONE, PASSWORD, full_name=STAFF_NAME, role="AUTHORITY")
    user, _ = ensure_staff_account(PHONE, PASSWORD)
    user.refresh_from_db()
    assert user.is_test_account


@pytest.mark.parametrize("phone, password", [("", PASSWORD), (PHONE, "")])
def test_refuses_to_run_without_the_env_settings(phone, password):
    with pytest.raises(CommandError, match="E2E_STAFF_PHONE"):
        ensure_staff_account(phone, password)


def test_refuses_a_weak_password():
    with pytest.raises(CommandError, match="Cannot create"):
        ensure_staff_account(PHONE, "12345678")
    assert not User.objects.exists()


@pytest.mark.parametrize("role, name, superuser", [
    ("ADMIN", STAFF_NAME, False),         # wrong role
    ("AUTHORITY", "Real Officer", False),  # someone's own account
    ("AUTHORITY", STAFF_NAME, True),       # a superuser
])
def test_never_runs_as_another_account(role, name, superuser):
    User.objects.create_user(PHONE, PASSWORD, full_name=name, role=role, is_superuser=superuser)
    with pytest.raises(CommandError, match="not the e2e test account"):
        ensure_staff_account(PHONE, PASSWORD)
