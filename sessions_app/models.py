import uuid
from datetime import datetime, timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


class Session(models.Model):
    SEMESTER_1 = "semester_1"
    SEMESTER_2 = "semester_2"
    SEMESTER_3 = "semester_3"
    SEMESTER_4 = "semester_4"
    SEMESTER_CHOICES = [
        (SEMESTER_1, "Semester 1"),
        (SEMESTER_2, "Semester 2"),
        (SEMESTER_3, "Semester 3"),
        (SEMESTER_4, "Semester 4"),
    ]

    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="teaching_sessions",
    )
    name = models.CharField(max_length=255)
    semester = models.CharField(max_length=20, choices=SEMESTER_CHOICES, default=SEMESTER_1)
    session_code = models.CharField(max_length=20, unique=True, blank=True)
    room = models.CharField(max_length=100)
    duration_minutes = models.PositiveIntegerField(default=60)
    session_date = models.DateField()
    start_time = models.TimeField()
    qr_expiry_minutes = models.PositiveIntegerField(default=15)
    late_arrival_minutes = models.PositiveIntegerField(default=10)
    wifi_ip = models.CharField(max_length=50)
    creation_ip = models.CharField(max_length=50, blank=True)
    qr_payload = models.TextField(blank=True)
    qr_image = models.ImageField(upload_to="qr_codes/", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-session_date", "-start_time")

    def save(self, *args, **kwargs):
        if not self.session_code:
            self.session_code = f"SM-{uuid.uuid4().hex[:8].upper()}"
        super().save(*args, **kwargs)

    @property
    def starts_at(self):
        naive = datetime.combine(self.session_date, self.start_time)
        return timezone.make_aware(naive, timezone.get_current_timezone())

    @property
    def ends_at(self):
        return self.starts_at + timedelta(minutes=self.duration_minutes)

    @property
    def qr_expires_at(self):
        return self.starts_at + timedelta(minutes=self.qr_expiry_minutes)

    @property
    def late_cutoff_at(self):
        return self.starts_at + timedelta(minutes=self.late_arrival_minutes)

    def __str__(self):
        return f"{self.name} ({self.session_code})"
