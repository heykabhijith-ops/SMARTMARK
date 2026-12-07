from __future__ import annotations

from datetime import timedelta
from secrets import choice
from typing import Any

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.core.mail import send_mail
from django.utils import timezone


SIGNUP_OTP_SESSION_KEY = "accounts.signup_otp"
LOGIN_OTP_SESSION_KEY = "accounts.login_otp"
OTP_LENGTH = 6
OTP_VALIDITY_SECONDS = getattr(settings, "OTP_VALIDITY_SECONDS", 300)


def generate_otp_code(length: int = OTP_LENGTH) -> str:
    return "".join(choice("0123456789") for _ in range(length))


def mask_email_address(email: str) -> str:
    local_part, _, domain = email.partition("@")
    if not local_part or not domain:
        return email
    if len(local_part) <= 2:
        masked_local = f"{local_part[0]}*" if len(local_part) == 2 else "*"
    else:
        masked_local = f"{local_part[0]}{'*' * (len(local_part) - 2)}{local_part[-1]}"
    return f"{masked_local}@{domain}"


def build_signup_signature(cleaned_data: dict[str, Any]) -> str:
    return "|".join(
        [
            (cleaned_data.get("role") or "").strip().lower(),
            (cleaned_data.get("full_name") or "").strip(),
            (cleaned_data.get("email") or "").strip().lower(),
            (cleaned_data.get("phone") or "").strip(),
            (cleaned_data.get("teacher_id") or "").strip().upper(),
            (cleaned_data.get("student_id") or "").strip().upper(),
        ]
    )


def clear_signup_otp(request) -> None:
    request.session.pop(SIGNUP_OTP_SESSION_KEY, None)
    request.session.modified = True


def clear_login_otp(request) -> None:
    request.session.pop(LOGIN_OTP_SESSION_KEY, None)
    request.session.modified = True


def _future_expiry_timestamp() -> float:
    return (timezone.now() + timedelta(seconds=OTP_VALIDITY_SECONDS)).timestamp()


def _is_expired(otp_session: dict[str, Any] | None) -> bool:
    if not otp_session:
        return True
    expires_at = otp_session.get("expires_at")
    if expires_at is None:
        return True
    return timezone.now().timestamp() > float(expires_at)


def _store_signup_otp_session(request, cleaned_data: dict[str, Any], otp_code: str) -> None:
    request.session[SIGNUP_OTP_SESSION_KEY] = {
        "signature": build_signup_signature(cleaned_data),
        "otp_hash": make_password(otp_code),
        "expires_at": _future_expiry_timestamp(),
        "verified": False,
        "email": cleaned_data["email"],
    }
    request.session.modified = True


def _store_login_otp_session(request, *, user_id: int, role: str, identifier: str, otp_code: str) -> None:
    request.session[LOGIN_OTP_SESSION_KEY] = {
        "user_id": user_id,
        "role": role,
        "identifier": identifier.strip().upper(),
        "otp_hash": make_password(otp_code),
        "expires_at": _future_expiry_timestamp(),
        "verified": False,
    }
    request.session.modified = True


def _mark_verified(session_key: str, request) -> None:
    otp_session = request.session.get(session_key, {})
    otp_session["verified"] = True
    otp_session["verified_at"] = timezone.now().timestamp()
    request.session[session_key] = otp_session
    request.session.modified = True


def send_signup_otp(request, cleaned_data: dict[str, Any]) -> str:
    otp_code = generate_otp_code()
    _store_signup_otp_session(request, cleaned_data, otp_code)
    send_mail(
        subject="SmartMark signup verification code",
        message=(
            f"Hello {cleaned_data['full_name']},\n\n"
            f"Your SmartMark signup verification code is {otp_code}.\n"
            f"It expires in {OTP_VALIDITY_SECONDS // 60} minutes.\n\n"
            "If you did not request this code, you can ignore this email."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[cleaned_data["email"]],
        fail_silently=False,
    )
    return otp_code


def send_login_otp(request, *, user, role: str, identifier: str) -> str:
    otp_code = generate_otp_code()
    _store_login_otp_session(
        request,
        user_id=user.pk,
        role=role,
        identifier=identifier,
        otp_code=otp_code,
    )
    send_mail(
        subject="SmartMark sign-in verification code",
        message=(
            f"Hello {user.full_name},\n\n"
            f"Your SmartMark sign-in verification code is {otp_code}.\n"
            f"It expires in {OTP_VALIDITY_SECONDS // 60} minutes.\n\n"
            "If you did not request this code, please reset your password."
        ),
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
        fail_silently=False,
    )
    return otp_code


def is_signup_otp_verified(request, cleaned_data: dict[str, Any]) -> bool:
    otp_session = request.session.get(SIGNUP_OTP_SESSION_KEY)
    if _is_expired(otp_session):
        clear_signup_otp(request)
        return False
    return bool(
        otp_session.get("verified")
        and otp_session.get("signature") == build_signup_signature(cleaned_data)
    )


def is_login_otp_verified(request, *, user_id: int, role: str, identifier: str) -> bool:
    otp_session = request.session.get(LOGIN_OTP_SESSION_KEY)
    if _is_expired(otp_session):
        clear_login_otp(request)
        return False
    return bool(
        otp_session.get("verified")
        and otp_session.get("user_id") == user_id
        and otp_session.get("role") == role
        and otp_session.get("identifier") == identifier.strip().upper()
    )


def verify_signup_otp(request, cleaned_data: dict[str, Any], otp_code: str) -> tuple[bool, str]:
    otp_session = request.session.get(SIGNUP_OTP_SESSION_KEY)
    if _is_expired(otp_session):
        clear_signup_otp(request)
        return False, "The signup OTP has expired. Request a new code."
    if otp_session.get("signature") != build_signup_signature(cleaned_data):
        return False, "Your signup details changed. Request a fresh OTP to continue."
    if not otp_code:
        return False, "Enter the OTP sent to your email."
    if not check_password(otp_code, otp_session.get("otp_hash", "")):
        return False, "The OTP you entered is not valid."
    _mark_verified(SIGNUP_OTP_SESSION_KEY, request)
    return True, "Email verified. You can complete registration now."


def verify_login_otp(request, *, user_id: int, role: str, identifier: str, otp_code: str) -> tuple[bool, str]:
    otp_session = request.session.get(LOGIN_OTP_SESSION_KEY)
    if _is_expired(otp_session):
        clear_login_otp(request)
        return False, "The sign-in OTP has expired. Request a new code."
    if (
        otp_session.get("user_id") != user_id
        or otp_session.get("role") != role
        or otp_session.get("identifier") != identifier.strip().upper()
    ):
        return False, "Your sign-in details changed. Request a fresh OTP to continue."
    if not otp_code:
        return False, "Enter the OTP sent to your email."
    if not check_password(otp_code, otp_session.get("otp_hash", "")):
        return False, "The OTP you entered is not valid."
    _mark_verified(LOGIN_OTP_SESSION_KEY, request)
    return True, "OTP verified. You can sign in now."
