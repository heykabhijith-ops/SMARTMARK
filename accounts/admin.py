from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    list_display = (
        "username",
        "full_name",
        "role",
        "teacher_id",
        "student_id",
        "email",
        "phone",
        "is_active",
    )
    list_filter = ("role", "is_staff", "is_superuser", "is_active")
    search_fields = (
        "username",
        "full_name",
        "teacher_id",
        "student_id",
        "email",
        "phone",
    )
    fieldsets = DjangoUserAdmin.fieldsets + (
        (
            "SmartMark profile",
            {
                "fields": (
                    "role",
                    "full_name",
                    "phone",
                    "teacher_id",
                    "student_id",
                )
            },
        ),
    )
    readonly_fields = ("last_login", "date_joined")
    add_fieldsets = DjangoUserAdmin.add_fieldsets + (
        (
            "SmartMark profile",
            {
                "fields": (
                    "role",
                    "full_name",
                    "email",
                    "phone",
                    "teacher_id",
                    "student_id",
                )
            },
        ),
    )
