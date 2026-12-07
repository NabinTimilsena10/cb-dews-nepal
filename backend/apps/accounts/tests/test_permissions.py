"""Every permission class is checked against every role. No database is needed."""
from types import SimpleNamespace

import pytest
from django.contrib.auth.models import AnonymousUser

from apps.accounts.models import User
from apps.accounts.permissions import (
    IsAdminRole,
    IsAuthority,
    IsAuthorityOrAdmin,
    IsCitizen,
    IsCoordinator,
)

ALLOWED = {
    IsCitizen: {"CITIZEN"},
    IsCoordinator: {"COORDINATOR"},
    IsAuthority: {"AUTHORITY"},
    IsAdminRole: {"ADMIN"},
    IsAuthorityOrAdmin: {"AUTHORITY", "ADMIN"},
}


def is_allowed(permission, user):
    return permission().has_permission(SimpleNamespace(user=user), view=None)


@pytest.mark.parametrize("role", User.Role.values)
@pytest.mark.parametrize("permission", ALLOWED)
def test_permission_allows_only_its_roles(permission, role):
    assert is_allowed(permission, User(role=role)) == (role in ALLOWED[permission])


@pytest.mark.parametrize("permission", ALLOWED)
def test_permission_rejects_visitors_who_are_not_logged_in(permission):
    assert not is_allowed(permission, AnonymousUser())
