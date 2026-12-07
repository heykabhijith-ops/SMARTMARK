from pathlib import Path
from tempfile import NamedTemporaryFile

from django.contrib import admin
from django.core.exceptions import ValidationError
from django.test import RequestFactory
from django.test import TestCase

from accounts.models import User

from .admin import BlockchainAuditLogAdmin
from .models import BlockchainAuditLog
from .services import update_env_config
from sessions_app.models import Session
from attendance.models import AttendanceRecord
from django.utils import timezone


class BlockchainConfigTests(TestCase):
    def test_update_env_config_replaces_and_appends_values(self):
        temp_file = NamedTemporaryFile(
            suffix=".env",
            dir=Path.cwd(),
            delete=False,
        )
        temp_file.close()
        env_path = Path(temp_file.name)
        try:
            env_path.write_text(
                "WEB3_PROVIDER_URI=http://127.0.0.1:7545\n"
                "CONTRACT_ADDRESS=\n"
                "DEBUG=True\n",
                encoding="utf-8",
            )

            update_env_config(
                {
                    "WEB3_PROVIDER_URI": "http://127.0.0.1:8545",
                    "CONTRACT_ADDRESS": "0x123",
                    "GANACHE_DEFAULT_ACCOUNT": "0x456",
                },
                env_path=env_path,
            )

            content = env_path.read_text(encoding="utf-8")
            self.assertIn("WEB3_PROVIDER_URI=http://127.0.0.1:8545", content)
            self.assertIn("CONTRACT_ADDRESS=0x123", content)
            self.assertIn("GANACHE_DEFAULT_ACCOUNT=0x456", content)
            self.assertIn("DEBUG=True", content)
        finally:
            env_path.unlink(missing_ok=True)


class BlockchainAuditLogImmutabilityTests(TestCase):
    def setUp(self):
        self.actor = User(
            role=User.TEACHER,
            full_name="Teacher One",
            email="teacher-blockchain@example.com",
            phone="1111111111",
            teacher_id="TB001",
        )
        self.actor.set_password("StrongPass123!")
        self.actor.save()

    def test_audit_log_cannot_be_edited_after_creation(self):
        log = BlockchainAuditLog.objects.create(
            event_type=BlockchainAuditLog.SESSION_CREATED,
            actor=self.actor,
            reference_code="SM-LOCKED",
            blockchain_status="recorded",
        )

        log.reference_code = "SM-MUTATED"

        with self.assertRaises(ValidationError):
            log.save()

    def test_audit_log_cannot_be_deleted(self):
        log = BlockchainAuditLog.objects.create(
            event_type=BlockchainAuditLog.QR_ISSUED,
            actor=self.actor,
            reference_code="SM-LOCKED",
            blockchain_status="recorded",
        )

        with self.assertRaises(ValidationError):
            log.delete()

    def test_admin_disables_mutating_permissions_for_audit_log(self):
        superuser = User.objects.create_superuser(username="admin", password="StrongPass123!")
        request = RequestFactory().get("/admin/blockchain/blockchainauditlog/")
        request.user = superuser
        model_admin = BlockchainAuditLogAdmin(BlockchainAuditLog, admin.site)

        self.assertFalse(model_admin.has_add_permission(request))
        self.assertFalse(model_admin.has_change_permission(request))
        self.assertFalse(model_admin.has_delete_permission(request))
        self.assertNotIn("delete_selected", model_admin.get_actions(request))

    def test_audit_log_survives_parent_record_deletion(self):
        session = Session.objects.create(
            teacher=self.actor,
            name="Immutable Session",
            room="Lab 1",
            duration_minutes=60,
            session_date=timezone.localdate(),
            start_time=timezone.localtime().time().replace(microsecond=0),
            qr_expiry_minutes=15,
            late_arrival_minutes=10,
            wifi_ip="127.0.0.1",
            creation_ip="127.0.0.1",
        )
        student = User(
            role=User.STUDENT,
            full_name="Student One",
            email="student-blockchain@example.com",
            phone="2222222222",
            student_id="SB001",
        )
        student.set_password("StrongPass123!")
        student.save()
        record = AttendanceRecord.objects.create(
            session=session,
            student=student,
            status=AttendanceRecord.PRESENT,
            scanned_wifi_ip="127.0.0.1",
            validation_notes="Verified",
            qr_payload_snapshot="payload",
            blockchain_status="recorded",
        )
        log = BlockchainAuditLog.objects.create(
            event_type=BlockchainAuditLog.ATTENDANCE_RECORDED,
            actor=student,
            session=session,
            attendance_record=record,
            reference_code="SM-IMMUTABLE",
            blockchain_status="recorded",
        )

        session.delete()
        log.refresh_from_db()

        self.assertIsNone(log.session)
        self.assertIsNone(log.attendance_record)
