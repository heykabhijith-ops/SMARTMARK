import re
from io import StringIO

from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.core.management import call_command
from django.test import Client, TestCase
from django.test.utils import override_settings
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode

from .forms import LoginForm
from .models import User


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class AccountFlowTests(TestCase):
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

    def _extract_otp(self):
        match = re.search(r"\b(\d{6})\b", mail.outbox[-1].body)
        self.assertIsNotNone(match)
        return match.group(1)

    def test_login_form_rejects_mismatched_role(self):
        invalid_form = LoginForm(
            data={
                "role": User.STUDENT,
                "identifier": "T001",
                "password": "StrongPass123!",
            }
        )
        self.assertFalse(invalid_form.is_valid())

        valid_form = LoginForm(
            data={
                "role": User.TEACHER,
                "identifier": "T001",
                "password": "StrongPass123!",
            }
        )
        self.assertTrue(valid_form.is_valid())

    def test_superuser_visiting_root_returns_to_public_login(self):
        admin_user = User.objects.create_superuser(
            username="siteadmin",
            email="admin@example.com",
            password="AdminPass123!",
            full_name="Site Admin",
            phone="9999999999",
        )
        client = Client()
        client.force_login(admin_user)
        response = client.get(reverse("core:home"), follow=True)
        self.assertRedirects(response, reverse("accounts:login"))
        self.assertEqual(admin_user.role, User.ADMIN)
        self.assertEqual(response.wsgi_request.user.is_anonymous, True)

    def test_login_form_rejects_superuser_from_website(self):
        admin_user = User.objects.create_superuser(
            username="siteadmin",
            email="admin@example.com",
            password="AdminPass123!",
            full_name="Site Admin",
            phone="9999999999",
        )
        form = LoginForm(
            data={
                "role": User.TEACHER,
                "identifier": admin_user.username,
                "password": "AdminPass123!",
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn("Invalid role, ID number, or password.", form.errors["__all__"][0])
        self.assertEqual(list(form.fields["role"].choices), list(User.PUBLIC_ROLE_CHOICES))

    def test_seed_admin_command_creates_superuser(self):
        stdout = StringIO()
        call_command(
            "seed_admin",
            username="siteadmin",
            email="admin@example.com",
            password="AdminPass123!",
            stdout=stdout,
        )
        admin_user = User.objects.get(username="siteadmin")
        self.assertTrue(admin_user.is_superuser)
        self.assertTrue(admin_user.is_staff)
        self.assertEqual(admin_user.role, User.ADMIN)

    def test_signup_requires_verified_otp_before_creating_user(self):
        client = Client()
        response = client.post(
            reverse("accounts:signup"),
            data={
                "role": User.TEACHER,
                "full_name": "Teacher Two",
                "email": "teacher2@example.com",
                "phone": "2222222222",
                "teacher_id": "T002",
                "student_id": "",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(User.objects.filter(teacher_id="T002").exists())
        self.assertContains(response, "Verify the OTP sent to your email before completing registration.")

    def test_signup_otp_flow_creates_teacher_and_redirects_to_login(self):
        client = Client()
        payload = {
            "role": User.TEACHER,
            "full_name": "Teacher Two",
            "email": "teacher2@example.com",
            "phone": "2222222222",
            "teacher_id": "T002",
            "student_id": "",
            "password1": "StrongPass123!",
            "password2": "StrongPass123!",
        }

        send_response = client.post(reverse("accounts:signup_send_otp"), data=payload)
        self.assertEqual(send_response.status_code, 200)
        self.assertEqual(send_response.json()["ok"], True)
        self.assertEqual(len(mail.outbox), 1)

        verify_response = client.post(
            reverse("accounts:signup_verify_otp"),
            data={**payload, "otp_code": self._extract_otp()},
        )
        self.assertEqual(verify_response.status_code, 200)
        self.assertEqual(verify_response.json()["ok"], True)

        response = client.post(reverse("accounts:signup"), data=payload)
        created_user = User.objects.get(teacher_id="T002")
        self.assertFalse(created_user.is_superuser)
        self.assertRedirects(response, reverse("accounts:login"))

    def test_student_signup_otp_flow_creates_student_account(self):
        client = Client()
        payload = {
            "role": User.STUDENT,
            "full_name": "Student Two",
            "email": "student2@example.com",
            "phone": "3333333333",
            "teacher_id": "",
            "student_id": "S002",
            "password1": "StrongPass123!",
            "password2": "StrongPass123!",
        }

        client.post(reverse("accounts:signup_send_otp"), data=payload)
        verify_response = client.post(
            reverse("accounts:signup_verify_otp"),
            data={**payload, "otp_code": self._extract_otp()},
        )

        self.assertEqual(verify_response.status_code, 200)
        response = client.post(reverse("accounts:signup"), data=payload)
        self.assertRedirects(response, reverse("accounts:login"))
        self.assertTrue(User.objects.filter(student_id="S002").exists())

    def test_login_requires_verified_otp(self):
        client = Client()
        response = client.post(
            reverse("accounts:login"),
            data={
                "role": User.TEACHER,
                "identifier": "T001",
                "password": "StrongPass123!",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Verify the OTP sent to your email before signing in.")

    def test_login_otp_flow_signs_in_teacher(self):
        client = Client()
        payload = {
            "role": User.TEACHER,
            "identifier": "T001",
            "password": "StrongPass123!",
        }

        send_response = client.post(reverse("accounts:login_send_otp"), data=payload)
        self.assertEqual(send_response.status_code, 200)
        self.assertEqual(send_response.json()["ok"], True)
        self.assertEqual(len(mail.outbox), 1)

        verify_response = client.post(
            reverse("accounts:login_verify_otp"),
            data={**payload, "otp_code": self._extract_otp()},
        )
        self.assertEqual(verify_response.status_code, 200)
        self.assertEqual(verify_response.json()["ok"], True)

        response = client.post(reverse("accounts:login"), data=payload)
        self.assertRedirects(response, reverse("core:teacher_dashboard"))

    def test_password_reset_confirm_redirects_to_sign_in(self):
        uid = urlsafe_base64_encode(force_bytes(self.teacher.pk))
        token = default_token_generator.make_token(self.teacher)
        confirm_url = reverse("password_reset_confirm", kwargs={"uidb64": uid, "token": token})

        initial_response = self.client.get(confirm_url, follow=True)

        response = self.client.post(
            initial_response.request["PATH_INFO"],
            data={
                "new_password1": "NewStrongPass123!",
                "new_password2": "NewStrongPass123!",
            },
            follow=True,
        )

        self.assertRedirects(response, reverse("accounts:login"))
        self.assertContains(response, "Sign In")

    def test_admin_system_health_route_is_available(self):
        admin_user = User.objects.create_superuser(
            username="admin",
            email="admin@example.com",
            password="AdminPass123!",
            full_name="Site Admin",
            phone="9999999999",
        )
        client = Client()
        client.force_login(admin_user)
        response = client.get(reverse("admin_system_health"))
        self.assertEqual(response.status_code, 200)

    def test_create_superuser_works_without_role_prompt_fields(self):
        admin_user = User.objects.create_superuser(
            username="rootadmin",
            password="AdminPass123!",
        )
        self.assertTrue(admin_user.is_superuser)
        self.assertTrue(admin_user.is_staff)
        self.assertEqual(User.REQUIRED_FIELDS, [])
        self.assertEqual(admin_user.username, "rootadmin")
        self.assertEqual(admin_user.role, User.ADMIN)

    def test_signed_in_superuser_can_open_public_signup_page(self):
        admin_user = User.objects.create_superuser(
            username="admin",
            password="AdminPass123!",
        )
        client = Client()
        client.force_login(admin_user)

        response = client.get(reverse("accounts:signup"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Create Account")
        response = client.get(reverse("core:home"))
        self.assertEqual(response.wsgi_request.user.is_anonymous, True)

    def test_superuser_visiting_root_is_returned_to_public_login_flow(self):
        admin_user = User.objects.create_superuser(
            username="adminroot",
            password="AdminPass123!",
        )
        client = Client()
        client.force_login(admin_user)

        response = client.get(reverse("core:home"), follow=True)

        self.assertRedirects(response, reverse("accounts:login"))
        self.assertContains(response, "Sign In")
        self.assertEqual(response.wsgi_request.user.is_anonymous, True)
