from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("attendance", "0001_initial"),
        ("sessions_app", "0002_session_creation_ip"),
    ]

    operations = [
        migrations.CreateModel(
            name="BlockchainAuditLog",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                (
                    "event_type",
                    models.CharField(
                        choices=[
                            ("session_created", "Session created"),
                            ("qr_issued", "QR issued"),
                            ("attendance_recorded", "Attendance recorded"),
                        ],
                        max_length=40,
                    ),
                ),
                ("reference_code", models.CharField(blank=True, max_length=100)),
                ("payload_hash", models.CharField(blank=True, max_length=255)),
                ("blockchain_status", models.CharField(default="pending", max_length=30)),
                ("tx_hash", models.CharField(blank=True, max_length=255)),
                ("payload_snapshot", models.TextField(blank=True)),
                ("error_message", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                (
                    "actor",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.SET_NULL,
                        related_name="blockchain_audit_logs",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
                (
                    "attendance_record",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="blockchain_logs",
                        to="attendance.attendancerecord",
                    ),
                ),
                (
                    "session",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="blockchain_logs",
                        to="sessions_app.session",
                    ),
                ),
            ],
            options={"ordering": ("-created_at",)},
        ),
    ]
