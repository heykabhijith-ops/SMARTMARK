from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import password_validators_help_text_html, validate_password
from django.core.exceptions import ValidationError

from .models import User


class LoginForm(forms.Form):
    role = forms.ChoiceField(
        choices=User.PUBLIC_ROLE_CHOICES,
        widget=forms.Select(attrs={"autocomplete": "off"}),
    )
    identifier = forms.CharField(
        label="ID Number",
        widget=forms.TextInput(
            attrs={
                "placeholder": "Enter your role ID number",
                "autocomplete": "username",
            }
        ),
    )
    password = forms.CharField(
        widget=forms.PasswordInput(
            attrs={
                "placeholder": "Enter your secure password",
                "autocomplete": "current-password",
            }
        ),
    )

    def clean(self):
        cleaned_data = super().clean()
        role = cleaned_data.get("role")
        identifier = cleaned_data.get("identifier")
        password = cleaned_data.get("password")
        if role and identifier and password:
            user = authenticate(identifier=identifier, password=password, role=role)
            if not user:
                raise forms.ValidationError("Invalid role, ID number, or password.")
            if user.is_superuser or user.is_staff:
                raise forms.ValidationError("Admin access is only available through Django admin.")
            cleaned_data["user"] = user
        return cleaned_data


class SignUpForm(forms.ModelForm):
    password1 = forms.CharField(
        label="Password",
        help_text=password_validators_help_text_html(),
        widget=forms.PasswordInput(
            attrs={
                "autocomplete": "new-password",
                "minlength": 8,
                "required": True,
            }
        ),
    )
    password2 = forms.CharField(
        label="Confirm password",
        widget=forms.PasswordInput(
            attrs={
                "autocomplete": "new-password",
                "minlength": 8,
                "required": True,
            }
        ),
    )

    class Meta:
        model = User
        fields = (
            "role",
            "full_name",
            "email",
            "phone",
            "teacher_id",
            "student_id",
        )
        widgets = {
            "role": forms.Select(attrs={"autocomplete": "off"}),
            "full_name": forms.TextInput(
                attrs={
                    "placeholder": "Enter your full name",
                    "minlength": 3,
                    "required": True,
                }
            ),
            "email": forms.EmailInput(
                attrs={
                    "placeholder": "name@example.com",
                    "autocomplete": "email",
                    "required": True,
                }
            ),
            "phone": forms.TextInput(
                attrs={
                    "placeholder": "Phone number",
                    "autocomplete": "tel",
                    "pattern": "^[0-9]{10,15}$",
                    "required": True,
                }
            ),
            "teacher_id": forms.TextInput(
                attrs={
                    "placeholder": "Teacher ID number",
                    "minlength": 3,
                }
            ),
            "student_id": forms.TextInput(
                attrs={
                    "placeholder": "Student ID number",
                    "minlength": 3,
                }
            ),
        }
        labels = {
            "full_name": "Full name",
            "email": "Mail ID",
            "phone": "Phone number",
            "teacher_id": "Teacher ID",
            "student_id": "Student ID",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["role"].choices = [("", "Select a role")] + list(User.PUBLIC_ROLE_CHOICES)

    def clean(self):
        cleaned_data = super().clean()
        role = cleaned_data.get("role")
        teacher_id = cleaned_data.get("teacher_id")
        student_id = cleaned_data.get("student_id")
        password1 = cleaned_data.get("password1")
        password2 = cleaned_data.get("password2")

        if role == User.TEACHER and not teacher_id:
            self.add_error("teacher_id", "Teacher ID is required for teacher accounts.")
        if role == User.STUDENT and not student_id:
            self.add_error("student_id", "Student ID is required for student accounts.")
        if password1:
            try:
                validate_password(password1, self.instance)
            except ValidationError as exc:
                self.add_error("password1", exc)
        if password1 and password2 and password1 != password2:
            self.add_error("password2", "Passwords do not match.")
        return cleaned_data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])
        if user.role == User.TEACHER:
            user.student_id = None
        if user.role == User.STUDENT:
            user.teacher_id = None
        if commit:
            user.save()
        return user


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("full_name", "email", "phone")
        labels = {
            "full_name": "Full name",
            "email": "Mail ID",
            "phone": "Phone number",
        }
