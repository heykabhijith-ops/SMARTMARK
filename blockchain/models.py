from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class BlockchainAuditLog(models.Model):
    SESSION_CREATED = "session_created"
    QR_ISSUED = "qr_issued"
    ATTENDANCE_RECORDED = "attendance_recorded"
    EVENT_CHOICES = [
        (SESSION_CREATED, "Session created"),
        (QR_ISSUED, "QR issued"),
        (ATTENDANCE_RECORDED, "Attendance recorded"),
    ]

    event_type = models.CharField(max_length=40, choices=EVENT_CHOICES)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="blockchain_audit_logs",
    )
    session = models.ForeignKey(
        "sessions_app.Session",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="blockchain_logs",
    )
    attendance_record = models.ForeignKey(
        "attendance.AttendanceRecord",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="blockchain_logs",
    )
    reference_code = models.CharField(max_length=100, blank=True)
    payload_hash = models.CharField(max_length=255, blank=True)
    blockchain_status = models.CharField(max_length=30, default="pending")
    tx_hash = models.CharField(max_length=255, blank=True)
    payload_snapshot = models.TextField(blank=True)
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)

    def save(self, *args, **kwargs):
        if self.pk and type(self).objects.filter(pk=self.pk).exists():
            raise ValidationError("Blockchain audit logs are immutable and cannot be edited.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError("Blockchain audit logs are immutable and cannot be deleted.")

    def __str__(self):
        return f"{self.get_event_type_display()} [{self.reference_code or self.id}]"
