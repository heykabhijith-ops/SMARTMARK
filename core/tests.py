from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from sessions_app.models import Session

from .services import calculate_teacher_current_streak, student_dashboard_metrics, teacher_dashboard_metrics


class CoreServiceTests(TestCase):
    def test_teacher_current_streak_counts_consecutive_session_days(self):
        teacher = User(
            role=User.TEACHER,
            full_name="Teacher One",
            email="teacher@example.com",
            phone="1111111111",
            teacher_id="T001",
        )
        teacher.set_password("StrongPass123!")
        teacher.save()

        today = timezone.localdate()
        for offset in [0, 1, 2]:
            Session.objects.create(
                teacher=teacher,
                name=f"Session {offset}",
                room="Lab 1",
                duration_minutes=60,
                session_date=today - timedelta(days=offset),
                start_time=timezone.localtime().time().replace(microsecond=0),
                qr_expiry_minutes=20,
                late_arrival_minutes=10,
                wifi_ip="127.0.0.1",
                creation_ip="127.0.0.1",
            )

        self.assertEqual(calculate_teacher_current_streak(teacher), 3)

    def test_dashboard_metrics_expose_attendance_and_streak_data(self):
        teacher = User(
            role=User.TEACHER,
            full_name="Teacher One",
            email="teacher-metrics@example.com",
            phone="1111111111",
            teacher_id="T010",
        )
        teacher.set_password("StrongPass123!")
        teacher.save()

        student = User(
            role=User.STUDENT,
            full_name="Student One",
            email="student-metrics@example.com",
            phone="2222222222",
            student_id="S010",
        )
        student.set_password("StrongPass123!")
        student.save()

        session = Session.objects.create(
            teacher=teacher,
            name="Metrics Session",
            room="Lab 2",
            duration_minutes=60,
            session_date=timezone.localdate(),
            start_time=timezone.localtime().time().replace(microsecond=0),
            qr_expiry_minutes=20,
            late_arrival_minutes=10,
            wifi_ip="127.0.0.1",
            creation_ip="127.0.0.1",
        )

        student_metrics = student_dashboard_metrics(student)
        teacher_metrics = teacher_dashboard_metrics(teacher)

        self.assertEqual(student_metrics["attendance_rate"], 0.0)
        self.assertEqual(student_metrics["sessions_joined"], 0)
        self.assertEqual(teacher_metrics["total_sessions"], 1)
        self.assertGreaterEqual(teacher_metrics["current_streak"], 1)
        self.assertIn("tier", student_metrics["streak_meta"])
        self.assertIn("tier", teacher_metrics["streak_meta"])
