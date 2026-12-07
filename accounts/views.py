from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.urls import reverse_lazy
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .forms import LoginForm, ProfileForm, SignUpForm
from .models import User
from .otp import (
    OTP_VALIDITY_SECONDS,
    clear_login_otp,
    clear_signup_otp,
    is_login_otp_verified,
    is_signup_otp_verified,
    mask_email_address,
    send_login_otp,
    send_signup_otp,
    verify_login_otp,
    verify_signup_otp,
)


def _home_for(user):
    if user.is_superuser or user.is_staff:
        return "admin:index"
    return "core:teacher_dashboard" if user.is_teacher else "core:student_dashboard"


def login_view(request):
    if request.user.is_authenticated:
        if request.user.is_superuser:
            logout(request)
            messages.info(request, "Admin accounts sign in through Django admin. You can use this page for teacher or student access.")
        else:
            return redirect(_home_for(request.user))

    form = LoginForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.cleaned_data["user"]
        if not is_login_otp_verified(
            request,
            user_id=user.pk,
            role=form.cleaned_data["role"],
            identifier=form.cleaned_data["identifier"],
        ):
            form.add_error(None, "Verify the OTP sent to your email before signing in.")
        else:
            login(request, user)
            clear_login_otp(request)
            messages.success(request, f"Welcome back, {user.full_name}. Sign in successful.")
            return redirect(_home_for(user))
    return render(request, "accounts/login.html", {"form": form})


def signup_view(request):
    if request.user.is_authenticated:
        if request.user.is_superuser:
            logout(request)
            messages.info(request, "Admin accounts stay in Django admin. Create Account is for teacher and student signup.")
        else:
            return redirect(_home_for(request.user))

    form = SignUpForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        if not is_signup_otp_verified(request, form.cleaned_data):
            form.add_error(None, "Verify the OTP sent to your email before completing registration.")
        else:
            user = form.save()
            clear_signup_otp(request)
            messages.success(request, f"Account created for {user.full_name}. Please sign in with your ID number and password.")
            return redirect("accounts:login")
    return render(request, "accounts/signup.html", {"form": form})


@login_required
def profile_view(request):
    form = ProfileForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Profile updated successfully.")
        return redirect("accounts:profile")
    return render(request, "accounts/profile.html", {"form": form})


def logout_view(request):
    logout(request)
    clear_login_otp(request)
    messages.info(request, "You have been signed out.")
    return redirect("accounts:login")


def _first_error_message(form) -> str:
    for _, errors in form.errors.items():
        if errors:
            return errors[0]
    return "Please review the form details and try again."


@require_POST
def signup_send_otp_view(request):
    form = SignUpForm(request.POST)
    if not form.is_valid():
        clear_signup_otp(request)
        return JsonResponse(
            {
                "ok": False,
                "message": _first_error_message(form),
                "errors": form.errors.get_json_data(),
            },
            status=400,
        )

    try:
        send_signup_otp(request, form.cleaned_data)
    except Exception:
        clear_signup_otp(request)
        return JsonResponse(
            {
                "ok": False,
                "message": "SmartMark could not send the OTP email right now. Check your email settings and try again.",
            },
            status=500,
        )

    return JsonResponse(
        {
            "ok": True,
            "message": f"OTP sent to {mask_email_address(form.cleaned_data['email'])}.",
            "expires_in": OTP_VALIDITY_SECONDS,
        }
    )


@require_POST
def signup_verify_otp_view(request):
    form = SignUpForm(request.POST)
    if not form.is_valid():
        return JsonResponse(
            {
                "ok": False,
                "message": _first_error_message(form),
                "errors": form.errors.get_json_data(),
            },
            status=400,
        )

    verified, message = verify_signup_otp(
        request,
        form.cleaned_data,
        request.POST.get("otp_code", "").strip(),
    )
    return JsonResponse({"ok": verified, "message": message}, status=200 if verified else 400)


@require_POST
def login_send_otp_view(request):
    form = LoginForm(request.POST)
    if not form.is_valid():
        clear_login_otp(request)
        return JsonResponse(
            {
                "ok": False,
                "message": _first_error_message(form),
                "errors": form.errors.get_json_data(),
            },
            status=400,
        )

    user = form.cleaned_data["user"]
    try:
        send_login_otp(
            request,
            user=user,
            role=form.cleaned_data["role"],
            identifier=form.cleaned_data["identifier"],
        )
    except Exception:
        clear_login_otp(request)
        return JsonResponse(
            {
                "ok": False,
                "message": "SmartMark could not send the OTP email right now. Check your email settings and try again.",
            },
            status=500,
        )

    return JsonResponse(
        {
            "ok": True,
            "message": f"OTP sent to {mask_email_address(user.email)}.",
            "expires_in": OTP_VALIDITY_SECONDS,
        }
    )


@require_POST
def login_verify_otp_view(request):
    form = LoginForm(request.POST)
    if not form.is_valid():
        return JsonResponse(
            {
                "ok": False,
                "message": _first_error_message(form),
                "errors": form.errors.get_json_data(),
            },
            status=400,
        )

    user = form.cleaned_data["user"]
    verified, message = verify_login_otp(
        request,
        user_id=user.pk,
        role=form.cleaned_data["role"],
        identifier=form.cleaned_data["identifier"],
        otp_code=request.POST.get("otp_code", "").strip(),
    )
    return JsonResponse({"ok": verified, "message": message}, status=200 if verified else 400)


class SmartMarkPasswordResetView(auth_views.PasswordResetView):
    template_name = "accounts/password_reset_form.html"
    email_template_name = "accounts/password_reset_email.html"
    subject_template_name = "accounts/password_reset_subject.txt"
    success_url = reverse_lazy("password_reset_done")

    def form_valid(self, form):
        messages.success(self.request, "Password reset instructions were prepared. Check your email inbox.")
        return super().form_valid(form)


class SmartMarkPasswordResetDoneView(auth_views.PasswordResetDoneView):
    template_name = "accounts/password_reset_done.html"


class SmartMarkPasswordResetConfirmView(auth_views.PasswordResetConfirmView):
    template_name = "accounts/password_reset_confirm.html"
    success_url = reverse_lazy("accounts:login")

    def form_valid(self, form):
        messages.success(self.request, "Password reset successful. Sign in with your new password.")
        return super().form_valid(form)
