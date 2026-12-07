"""Tests for the custom User model. All people and numbers here are made up."""
import pytest
from django.contrib.auth import authenticate
from django.core.exceptions import ValidationError
from django.urls import reverse

from apps.accounts.models import User

PHONE = "9800000001"
PASSWORD = "Test-pass-4821"

pytestmark = pytest.mark.django_db


def make_user(phone=PHONE, **extra):
    return User.objects.create_user(phone, PASSWORD, full_name="Test User", **extra)


def test_create_user():
    user = make_user()

    assert user.phone == PHONE
    assert user.email == ""
    assert user.password != PASSWORD  # stored as a hash
    assert user.check_password(PASSWORD)
    assert not user.is_staff
    assert not user.is_superuser


def test_default_role_and_language():
    user = make_user()

    assert user.role == User.Role.CITIZEN
    assert user.preferred_language == User.Language.NEPALI


def test_create_superuser():
    user = User.objects.create_superuser(PHONE, PASSWORD, full_name="Test Admin")

    assert user.is_staff
    assert user.is_superuser
    assert user.role == User.Role.ADMIN


@pytest.mark.parametrize(
    "bad_phone",
    [
        "",
        "980000000",  # 9 digits
        "98000000011",  # 11 digits
        "8800000001",  # does not start with 9
        "98000abc01",  # letters
        "+919800000001",  # Indian country code
    ],
)
def test_bad_phone_is_rejected(bad_phone):
    with pytest.raises(ValidationError) as error:
        make_user(bad_phone)

    assert "phone" in error.value.message_dict
    assert User.objects.count() == 0


@pytest.mark.parametrize(
    "typed", ["+9779800000001", "9779800000001", "009779800000001", "+977 980-0000001"]
)
def test_phone_is_stored_normalised(typed):
    user = make_user(typed)

    user.refresh_from_db()
    assert user.phone == PHONE


def test_same_phone_in_another_format_is_a_duplicate():
    make_user()

    with pytest.raises(ValidationError):
        make_user("+977 9800000001")


def test_login_works_with_country_code():
    user = make_user()

    assert authenticate(username="+977 9800000001", password=PASSWORD) == user


def test_admin_can_list_open_and_add_users(client):
    existing = make_user()
    admin = User.objects.create_superuser("9800000003", PASSWORD, full_name="Test Admin")
    client.force_login(admin)

    assert client.get(reverse("admin:accounts_user_changelist"), {"q": PHONE}).status_code == 200
    assert client.get(reverse("admin:accounts_user_change", args=[existing.pk])).status_code == 200

    response = client.post(
        reverse("admin:accounts_user_add"),
        {
            "phone": "+977 9800000002",
            "full_name": "Added In Admin",
            "role": User.Role.COORDINATOR,
            "preferred_language": User.Language.ENGLISH,
            "usable_password": "true",
            "password1": PASSWORD,
            "password2": PASSWORD,
        },
    )

    assert response.status_code == 302  # redirect means the form was accepted
    assert User.objects.get(phone="9800000002").role == User.Role.COORDINATOR
