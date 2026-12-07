from django.contrib.auth.models import AbstractUser, UserManager
from django.core.exceptions import ValidationError
from django.db import models


class SmartMarkUserManager(UserManager):
    def create_superuser(self, username, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("role", User.ADMIN)
        extra_fields.setdefault("full_name", username)
        extra_fields.setdefault("email", f"{username}@smartmark.local")
        extra_fields.setdefault("phone", "0000000000")
        email = extra_fields.pop("email")
        return super().create_superuser(username, email, password, **extra_fields)


class User(AbstractUser):
    ADMIN = "admin"
    TEACHER = "teacher"
    STUDENT = "student"
    ROLE_CHOICES = [
        (ADMIN, "Admin"),
        (TEACHER, "Teacher"),
        (STUDENT, "Student"),
    ]
    PUBLIC_ROLE_CHOICES = [
        (TEACHER, "Teacher"),
        (STUDENT, "Student"),
    ]

    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    full_name = models.CharField(max_length=255)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=20)
    teacher_id = models.CharField(max_length=50, unique=True, blank=True, null=True)
    student_id = models.CharField(max_length=50, unique=True, blank=True, null=True)

    objects = SmartMarkUserManager()

    REQUIRED_FIELDS = []

    def clean(self):
        super().clean()
        if self.is_superuser:
            self.role = self.ADMIN
            self.teacher_id = None
            self.student_id = None
            return
        if not self.role:
            raise ValidationError("Teacher or student role is required.")
        if not self.full_name:
            raise ValidationError("Full name is required.")
        if not self.email:
            raise ValidationError("Email is required.")
        if not self.phone:
            raise ValidationError("Phone number is required.")
        if self.role == self.TEACHER and not self.teacher_id:
            raise ValidationError("Teacher accounts require a teacher ID.")
        if self.role == self.STUDENT and not self.student_id:
            raise ValidationError("Student accounts require a student ID.")
        if self.role == self.TEACHER:
            self.student_id = None
        if self.role == self.STUDENT:
            self.teacher_id = None

    def save(self, *args, **kwargs):
        identifier = None
        if self.role == self.TEACHER:
            identifier = self.teacher_id
        elif self.role == self.STUDENT:
            identifier = self.student_id
        if identifier:
            self.username = identifier
        self.full_clean()
        super().save(*args, **kwargs)

    @property
    def login_id(self):
        if self.is_superuser:
            return self.username or self.email
        return self.teacher_id if self.role == self.TEACHER else self.student_id

    @property
    def is_teacher(self):
        return self.role == self.TEACHER

    @property
    def is_student(self):
        return self.role == self.STUDENT

    @property
    def is_admin(self):
        return self.role == self.ADMIN or self.is_superuser

    @property
    def portal_role_label(self):
        if self.is_admin:
            return "Admin"
        return self.get_role_display()

    @property
    def identifier_label(self):
        if self.is_superuser:
            return "Admin Username"
        return "Teacher ID" if self.is_teacher else "Student ID"

    def __str__(self):
        return f"{self.full_name} ({self.login_id})"
