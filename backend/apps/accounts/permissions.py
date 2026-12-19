"""Role checks for API views, for example: permission_classes = [IsAuthorityOrAdmin]

Each class matches exact roles: an ADMIN does not pass IsCoordinator.
"""
from rest_framework.permissions import BasePermission

from .models import User


class HasRole(BasePermission):
    """Shared logic. The classes below only say which roles are allowed."""

    allowed_roles = []

    def has_permission(self, request, view):
        return request.user.is_authenticated and request.user.role in self.allowed_roles


class IsCitizen(HasRole):
    allowed_roles = [User.Role.CITIZEN]


class IsCoordinator(HasRole):
    allowed_roles = [User.Role.COORDINATOR]


class IsAuthority(HasRole):
    allowed_roles = [User.Role.AUTHORITY]


class IsAdminRole(HasRole):
    allowed_roles = [User.Role.ADMIN]


class IsAuthorityOrAdmin(HasRole):
    allowed_roles = [User.Role.AUTHORITY, User.Role.ADMIN]


class IsStaffReader(HasRole):
    """May READ the authority dashboard. Ward coordinators read only; changing alerts
    still needs IsAuthorityOrAdmin."""

    allowed_roles = [User.Role.COORDINATOR, User.Role.AUTHORITY, User.Role.ADMIN]
