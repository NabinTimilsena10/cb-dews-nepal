from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    """Django's user admin (with safe password handling), adapted to our fields."""

    list_display = ["phone", "full_name", "role", "preferred_language", "is_active", "created_at"]
    list_filter = ["role", "preferred_language", "is_active", "is_staff"]
    search_fields = ["phone", "full_name", "email"]
    ordering = ["-created_at"]
    readonly_fields = ["last_login", "created_at", "updated_at"]

    # Sections on the "change user" page.
    fieldsets = [
        (None, {"fields": ["phone", "password"]}),
        ("Profile", {"fields": ["full_name", "email", "preferred_language"]}),
        (
            "Access",
            {"fields": ["role", "is_active", "is_staff", "is_superuser", "groups", "user_permissions"]},
        ),
        ("Dates", {"fields": ["last_login", "created_at", "updated_at"]}),
    ]

    # Fields on the "add user" page.
    add_fieldsets = [
        (
            None,
            {
                "classes": ["wide"],
                "fields": [
                    "phone", "full_name", "email", "role", "preferred_language",
                    "usable_password", "password1", "password2",
                ],
            },
        ),
    ]
