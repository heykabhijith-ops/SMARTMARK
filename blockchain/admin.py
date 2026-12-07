from django.contrib import admin

from .models import BlockchainAuditLog


@admin.register(BlockchainAuditLog)
class BlockchainAuditLogAdmin(admin.ModelAdmin):
    list_display = (
        "event_type",
        "reference_code",
        "actor",
        "blockchain_status",
        "tx_hash",
        "created_at",
    )
    list_filter = ("event_type", "blockchain_status", "created_at")
    search_fields = ("reference_code", "payload_hash", "tx_hash", "actor__username", "actor__email")
    readonly_fields = (
        "event_type",
        "actor",
        "session",
        "attendance_record",
        "reference_code",
        "payload_hash",
        "blockchain_status",
        "tx_hash",
        "payload_snapshot",
        "error_message",
        "created_at",
    )
    actions = None

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_actions(self, request):
        actions = super().get_actions(request)
        actions.pop("delete_selected", None)
        return actions
