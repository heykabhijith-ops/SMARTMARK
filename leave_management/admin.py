from django.contrib import admin

from .models import LeaveApplication


@admin.register(LeaveApplication)
class LeaveApplicationAdmin(admin.ModelAdmin):
    list_display = (
        "student",
        "teacher",
        "title",
        "status",
        "start_date",
        "end_date",
        "created_at",
    )
    list_filter = ("status", "start_date", "end_date")
    search_fields = ("student__full_name", "teacher__full_name", "title")
    readonly_fields = ("created_at", "reviewed_at")
