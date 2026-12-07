from django.contrib import admin

from .models import Session


@admin.register(Session)
class SessionAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "session_code",
        "teacher",
        "room",
        "session_date",
        "start_time",
        "wifi_ip",
        "created_at",
    )
    search_fields = ("name", "session_code", "teacher__full_name", "teacher__teacher_id")
    list_filter = ("session_date", "room")
    readonly_fields = ("session_code", "creation_ip", "qr_payload", "qr_image", "created_at", "updated_at")
