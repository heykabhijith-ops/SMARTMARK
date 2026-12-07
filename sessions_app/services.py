import io
from json import dumps

import qrcode
from django.core.files.base import ContentFile
from django.core.signing import BadSignature, dumps as signing_dumps, loads as signing_loads
from django.utils import timezone

from blockchain.services import BlockchainService


def build_session_payload(session, qr_issued_at=None):
    return {
        "session_id": session.id,
        "session_code": session.session_code,
        "session_name": session.name,
        "semester": session.semester,
        "semester_label": session.get_semester_display(),
        "teacher_id": session.teacher.login_id,
        "teacher_name": session.teacher.full_name,
        "teacher_email": session.teacher.email,
        "room": session.room,
        "duration_minutes": session.duration_minutes,
        "session_date": session.session_date.isoformat(),
        "start_time": session.start_time.isoformat(),
        "qr_expiry_minutes": session.qr_expiry_minutes,
        "late_arrival_minutes": session.late_arrival_minutes,
        "wifi_ip": session.wifi_ip,
        "creation_ip": session.creation_ip,
        "created_at": session.created_at.isoformat(),
        "qr_issued_at": (qr_issued_at or session.updated_at or session.created_at).isoformat(),
        "expires_at": session.qr_expires_at.isoformat(),
        "late_until": session.late_cutoff_at.isoformat(),
    }


def refresh_session_qr(session):
    payload = build_session_payload(session, qr_issued_at=timezone.now())
    signed_payload = signing_dumps(payload, salt="smartmark-session")

    qr = qrcode.QRCode(version=1, box_size=10, border=2)
    qr.add_data(signed_payload)
    qr.make(fit=True)
    image = qr.make_image(fill_color="black", back_color="white")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")

    session.qr_payload = signed_payload
    session.qr_image.save(
        f"{session.session_code}.png",
        ContentFile(buffer.getvalue()),
        save=False,
    )
    session.save(update_fields=["qr_payload", "qr_image", "updated_at"])
    BlockchainService().record_qr_issued(session)
    return signed_payload


def session_payload_pretty(session):
    if session.qr_payload:
        try:
            return dumps(signing_loads(session.qr_payload, salt="smartmark-session"), indent=2)
        except BadSignature:
            pass
    return dumps(build_session_payload(session), indent=2)
