from django.contrib import admin

from .models import AttendanceRecord


@admin.register(AttendanceRecord)
class AttendanceRecordAdmin(admin.ModelAdmin):
    list_display = (
        "teacher_name",
        "teacher_login_id",
        "student",
        "session",
        "session_date",
        "status",
        "scan_timestamp",
        "scanned_wifi_ip",
        "blockchain_status",
        "blockchain_tx_hash",
    )
    list_filter = (
        ("session__teacher", admin.RelatedOnlyFieldListFilter),
        "session__session_date",
        "scan_timestamp",
        "status",
        "blockchain_status",
    )
    date_hierarchy = "scan_timestamp"
    search_fields = (
        "student__full_name",
        "student__student_id",
        "session__session_code",
        "session__teacher__full_name",
        "session__teacher__teacher_id",
    )
    list_select_related = ("student", "session", "session__teacher")
    readonly_fields = (
        "teacher_name",
        "teacher_login_id",
        "student",
        "session",
        "session_date",
        "status",
        "scan_timestamp",
        "scanned_wifi_ip",
        "validation_notes",
        "qr_payload_snapshot",
        "blockchain_status",
        "blockchain_tx_hash",
        "low_attendance_alert_sent",
        "late_alert_sent",
    )
    fields = readonly_fields
    actions = None

    @admin.display(ordering="session__teacher__full_name", description="Teacher")
    def teacher_name(self, obj):
        return obj.session.teacher.full_name

    @admin.display(ordering="session__teacher__teacher_id", description="Teacher ID")
    def teacher_login_id(self, obj):
        return obj.session.teacher.login_id

    @admin.display(ordering="session__session_date", description="Session Date")
    def session_date(self, obj):
        return obj.session.session_date

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_view_permission(self, request, obj=None):
        return request.user.is_active and request.user.is_staff

    def get_actions(self, request):
        actions = super().get_actions(request)
        actions.pop("delete_selected", None)
        return actions
