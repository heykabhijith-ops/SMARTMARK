from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from blockchain.models import BlockchainAuditLog

from .forms import SessionForm
from .models import Session


class SessionFlowTests(TestCase):
    def setUp(self):
        self.teacher = User(
            role=User.TEACHER,
            full_name="Teacher One",
            email="teacher@example.com",
            phone="1111111111",
            teacher_id="T001",
        )
        self.teacher.set_password("StrongPass123!")
        self.teacher.save()
        self.client = Client()
        self.client.force_login(self.teacher)

    def test_session_create_auto_embeds_request_ip_and_creates_blockchain_logs(self):
        now = timezone.localtime()
        response = self.client.post(
            reverse("sessions_app:create"),
            data={
                "name": "Blockchain Systems",
                "semester": Session.SEMESTER_2,
                "room": "Lab 5",
                "duration_minutes": 45,
                "session_date": now.date().isoformat(),
                "start_time": now.strftime("%H:%M"),
                "qr_expiry_minutes": 20,
                "late_arrival_minutes": 10,
            },
            REMOTE_ADDR="192.168.1.25",
        )

        session = Session.objects.get(name="Blockchain Systems")
        self.assertRedirects(response, reverse("sessions_app:detail", kwargs={"pk": session.pk}))
        self.assertEqual(session.creation_ip, "192.168.1.25")
        self.assertEqual(session.wifi_ip, "192.168.1.25")
        self.assertEqual(session.semester, Session.SEMESTER_2)
        self.assertEqual(
            BlockchainAuditLog.objects.filter(session=session).values_list("event_type", flat=True).count(),
            2,
        )
        self.assertTrue(
            BlockchainAuditLog.objects.filter(
                session=session,
                event_type=BlockchainAuditLog.SESSION_CREATED,
            ).exists()
        )
        self.assertTrue(
            BlockchainAuditLog.objects.filter(
                session=session,
                event_type=BlockchainAuditLog.QR_ISSUED,
            ).exists()
        )

    def test_teacher_can_download_qr_as_jpg(self):
        now = timezone.localtime()
        session = Session.objects.create(
            teacher=self.teacher,
            name="Distributed Systems",
            semester=Session.SEMESTER_3,
            room="Lab 5",
            duration_minutes=45,
            session_date=now.date(),
            start_time=now.time().replace(microsecond=0),
            qr_expiry_minutes=20,
            late_arrival_minutes=10,
            wifi_ip="192.168.1.25",
            creation_ip="192.168.1.25",
        )
        from .services import refresh_session_qr

        refresh_session_qr(session)
        response = self.client.get(reverse("sessions_app:export_qr_jpg", kwargs={"pk": session.pk}))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/jpeg")

    def test_session_form_uses_new_default_qr_timing(self):
        form = SessionForm()

        self.assertEqual(form.fields["qr_expiry_minutes"].initial, 15)
        self.assertEqual(form.fields["late_arrival_minutes"].initial, 10)

    def test_session_form_exposes_four_semester_choices(self):
        form = SessionForm()

        self.assertEqual(
            list(form.fields["semester"].choices),
            Session.SEMESTER_CHOICES,
        )
