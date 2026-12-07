from django.core import mail
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from accounts.models import User

from .forms import LeaveApplicationForm
from .models import LeaveApplication


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class LeaveManagementTests(TestCase):
    def setUp(self):
        self.teacher = User(
            role=User.TEACHER,
            full_name="Teacher One",
            email="teacher@example.com",
            phone="1111111111",
            teacher_id="T-LEAVE-1",
        )
        self.teacher.set_password("StrongPass123!")
        self.teacher.save()

        self.student = User(
            role=User.STUDENT,
            full_name="Student One",
            email="student@example.com",
            phone="2222222222",
            student_id="S-LEAVE-1",
        )
        self.student.set_password("StrongPass123!")
        self.student.save()

        self.student_client = Client()
        self.student_client.force_login(self.student)

        self.teacher_client = Client()
        self.teacher_client.force_login(self.teacher)

    def test_student_can_submit_leave_request(self):
        response = self.student_client.post(
            reverse("leave_management:apply"),
            data={
                "teacher": self.teacher.pk,
                "title": "Medical Leave",
                "reason": "Fever and rest advised.",
                "start_date": "2026-03-24",
                "end_date": "2026-03-25",
            },
        )

        self.assertRedirects(response, reverse("leave_management:apply"))
        leave = LeaveApplication.objects.get(title="Medical Leave")
        self.assertEqual(leave.student, self.student)
        self.assertEqual(leave.teacher, self.teacher)
        self.assertEqual(leave.status, LeaveApplication.PENDING)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("New leave request", mail.outbox[0].subject)

    def test_teacher_can_approve_leave_request(self):
        leave = LeaveApplication.objects.create(
            student=self.student,
            teacher=self.teacher,
            title="Family Function",
            reason="Out of town.",
            start_date="2026-03-26",
            end_date="2026-03-27",
        )

        response = self.teacher_client.post(
            reverse("leave_management:review", kwargs={"pk": leave.pk, "decision": "approve"})
        )

        leave.refresh_from_db()
        self.assertRedirects(response, reverse("leave_management:teacher_list"))
        self.assertEqual(leave.status, LeaveApplication.APPROVED)
        self.assertIsNotNone(leave.reviewed_at)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("approved", mail.outbox[0].subject.lower())

    def test_leave_form_rejects_end_date_before_start_date(self):
        form = LeaveApplicationForm(
            data={
                "teacher": self.teacher.pk,
                "title": "Invalid Request",
                "reason": "Bad dates",
                "start_date": "2026-03-30",
                "end_date": "2026-03-29",
            },
            user=self.student,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("End date cannot be earlier than start date.", form.errors["end_date"])

    def test_teacher_leave_list_shows_attachment_link_when_present(self):
        leave = LeaveApplication.objects.create(
            student=self.student,
            teacher=self.teacher,
            title="Attachment Request",
            reason="Supporting document attached.",
            start_date="2026-04-01",
            end_date="2026-04-02",
            attachment="leave_docs/proof.pdf",
        )

        response = self.teacher_client.get(reverse("leave_management:teacher_list"))

        self.assertContains(response, leave.attachment.url)
        self.assertContains(response, "Open Attachment")
        self.assertContains(response, "Download")
        self.assertContains(response, "proof.pdf")
