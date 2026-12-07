from django.conf import settings
from django.db import models
from django.utils import timezone


class AttendanceRecord(models.Model):
    PRESENT = "present"
    LATE = "late"
    REJECTED = "rejected"
    STATUS_CHOICES = [
        (PRESENT, "Present"),
        (LATE, "Late"),
        (REJECTED, "Rejected"),
    ]

    session = models.ForeignKey(
        "sessions_app.Session",
        on_delete=models.CASCADE,
        related_name="attendance_records",
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="attendance_records",
    )
    status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    scanned_wifi_ip = models.CharField(max_length=50)
    validation_notes = models.TextField(blank=True)
    qr_payload_snapshot = models.TextField(blank=True)
    scan_timestamp = models.DateTimeField(default=timezone.now)
    blockchain_tx_hash = models.CharField(max_length=255, blank=True)
    blockchain_status = models.CharField(max_length=30, default="pending")
    low_attendance_alert_sent = models.BooleanField(default=False)
    late_alert_sent = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["session", "student"],
                name="unique_attendance_per_student_per_session",
            )
        ]
        ordering = ("-scan_timestamp",)

    def __str__(self):
        return f"{self.student.full_name} - {self.session.session_code}"
