from io import BytesIO
from unittest.mock import patch

from django.contrib import admin
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone
from PIL import Image

from accounts.models import User
from blockchain.models import BlockchainAuditLog
from core.services import calculate_student_attendance_rate
from sessions_app.models import Session
from sessions_app.services import refresh_session_qr

from .admin import AttendanceRecordAdmin
from .models import AttendanceRecord
from .services import mark_attendance


class AttendanceFlowTests(TestCase):
    def setUp(self):
        self.teacher = User(
            role=User.TEACHER,
            full_name="Teacher One",
            email="teacher@example.com",
            phone="1111111111",
            teacher_id="T001",
        )
        self.teacher.set_password("pass1234")
        self.teacher.save()

        self.student = User(
            role=User.STUDENT,
            full_name="Student One",
            email="student@example.com",
            phone="2222222222",
            student_id="S001",
        )
        self.student.set_password("pass1234")
        self.student.save()

        self.other_student = User(
            role=User.STUDENT,
            full_name="Student Two",
            email="student2@example.com",
            phone="3333333333",
            student_id="S002",
        )
        self.other_student.set_password("pass1234")
        self.other_student.save()

        now = timezone.localtime()
        self.session = Session.objects.create(
            teacher=self.teacher,
            name="Distributed Systems",
            session_code="DS-001",
            room="Lab-42",
            duration_minutes=60,
            session_date=now.date(),
            start_time=now.time().replace(microsecond=0),
            qr_expiry_minutes=30,
            late_arrival_minutes=10,
            wifi_ip="10.1.2.3",
            creation_ip="10.1.2.3",
        )
        refresh_session_qr(self.session)
        self.client = Client()
        self.client.force_login(self.student)

    def test_student_can_mark_attendance(self):
        result = mark_attendance(self.student, self.session.qr_payload, "10.1.2.3")
        self.assertTrue(result["success"])
        self.assertEqual(
            AttendanceRecord.objects.filter(session=self.session, student=self.student).count(),
            1,
        )
        self.assertTrue(
            BlockchainAuditLog.objects.filter(
                event_type=BlockchainAuditLog.ATTENDANCE_RECORDED,
                session=self.session,
                actor=self.student,
            ).exists()
        )

    def test_any_student_can_mark_attendance_without_roster_requirement(self):
        result = mark_attendance(self.other_student, self.session.qr_payload, "10.1.2.3")
        self.assertTrue(result["success"])

    def test_attendance_rate_uses_all_sessions_when_roster_is_not_required(self):
        another_teacher = User(
            role=User.TEACHER,
            full_name="Teacher Two",
            email="teacher2@example.com",
            phone="4444444444",
            teacher_id="T002",
        )
        another_teacher.set_password("pass1234")
        another_teacher.save()

        Session.objects.create(
            teacher=another_teacher,
            name="Unassigned Session",
            session_code="DS-002",
            room="Lab-43",
            duration_minutes=60,
            session_date=self.session.session_date,
            start_time=self.session.start_time,
            qr_expiry_minutes=30,
            late_arrival_minutes=10,
            wifi_ip="10.1.2.3",
            creation_ip="10.1.2.3",
        )

        mark_attendance(self.student, self.session.qr_payload, "10.1.2.3")
        self.assertEqual(calculate_student_attendance_rate(self.student), 50.0)

    def test_attendance_rejects_wifi_mismatch(self):
        result = mark_attendance(self.student, self.session.qr_payload, "10.1.9.99")
        self.assertFalse(result["success"])
        self.assertIn("WiFi IP validation failed", result["message"])

    def test_old_qr_payload_is_rejected_after_qr_refresh(self):
        old_payload = self.session.qr_payload
        refresh_session_qr(self.session)

        result = mark_attendance(self.student, old_payload, "10.1.2.3")

        self.assertFalse(result["success"])
        self.assertIn("stale", result["message"])

    def test_decode_upload_endpoint_returns_payload_for_student(self):
        buffer = BytesIO()
        Image.new("RGB", (4, 4), "white").save(buffer, format="PNG")
        upload = SimpleUploadedFile("qr.png", buffer.getvalue(), content_type="image/png")

        with patch("attendance.views.decode_uploaded_qr", return_value="signed-payload"):
            response = self.client.post(
                reverse("attendance:decode_upload"),
                data={"qr_image": upload},
            )

        self.assertEqual(response.status_code, 200)
        self.assertJSONEqual(response.content, {"qr_payload": "signed-payload"})


class AttendanceAdminTests(TestCase):
    def setUp(self):
        self.teacher = User(
            role=User.TEACHER,
            full_name="Teacher Admin View",
            email="teacher-admin@example.com",
            phone="1111111111",
            teacher_id="T-ADMIN-1",
        )
        self.teacher.set_password("pass1234")
        self.teacher.save()

        self.student = User(
            role=User.STUDENT,
            full_name="Student Admin View",
            email="student-admin@example.com",
            phone="2222222222",
            student_id="S-ADMIN-1",
        )
        self.student.set_password("pass1234")
        self.student.save()

        now = timezone.localtime()
        self.session = Session.objects.create(
            teacher=self.teacher,
            name="Admin Session",
            room="Lab-A",
            duration_minutes=60,
            session_date=now.date(),
            start_time=now.time().replace(microsecond=0),
            qr_expiry_minutes=30,
            late_arrival_minutes=10,
            wifi_ip="127.0.0.1",
            creation_ip="127.0.0.1",
        )
        self.record = AttendanceRecord.objects.create(
            session=self.session,
            student=self.student,
            status=AttendanceRecord.PRESENT,
            scanned_wifi_ip="127.0.0.1",
            validation_notes="Verified",
            qr_payload_snapshot="payload",
            blockchain_status="recorded",
            blockchain_tx_hash="0xabc",
        )

    def test_attendance_admin_is_view_only_and_shows_teacher_details(self):
        superuser = User.objects.create_superuser(username="admin", password="StrongPass123!")
        request = RequestFactory().get("/admin/attendance/attendancerecord/")
        request.user = superuser
        model_admin = AttendanceRecordAdmin(AttendanceRecord, admin.site)

        self.assertEqual(model_admin.teacher_name(self.record), self.teacher.full_name)
        self.assertEqual(model_admin.teacher_login_id(self.record), self.teacher.login_id)
        self.assertEqual(model_admin.session_date(self.record), self.session.session_date)
        self.assertFalse(model_admin.has_add_permission(request))
        self.assertFalse(model_admin.has_change_permission(request))
        self.assertFalse(model_admin.has_delete_permission(request))
        self.assertTrue(model_admin.has_view_permission(request))
        self.assertNotIn("delete_selected", model_admin.get_actions(request))
