import ipaddress
import json
from datetime import datetime

import cv2
import numpy as np
from django.core.signing import BadSignature, loads as signing_loads
from django.utils import timezone
import zxingcpp

from blockchain.services import BlockchainService
from core.email_utils import send_smartmark_mail
from sessions_app.models import Session

from .models import AttendanceRecord


def normalize_wifi_ip(value):
    return (value or "").strip()


def wifi_matches(expected_ip, scanned_ip):
    expected_ip = normalize_wifi_ip(expected_ip)
    scanned_ip = normalize_wifi_ip(scanned_ip)
    if not expected_ip or not scanned_ip:
        return False
    if expected_ip == scanned_ip:
        return True

    try:
        expected_addr = ipaddress.ip_address(expected_ip)
        scanned_addr = ipaddress.ip_address(scanned_ip)
    except ValueError:
        return False

    if expected_addr.version == 4 and scanned_addr.version == 4:
        private_prefixes = ("10.", "172.", "192.168.")
        if expected_ip.startswith(private_prefixes) and scanned_ip.startswith(private_prefixes):
            return expected_ip.split(".")[:3] == scanned_ip.split(".")[:3]
    return False


def parse_qr_payload(raw_payload):
    if not raw_payload or not raw_payload.strip():
        raise ValueError("QR payload is empty or invalid.")
    
    try:
        payload = signing_loads(raw_payload.strip(), salt="smartmark-session")
        
        # Validate required fields
        required_fields = ["session_id", "session_code", "expires_at", "late_until"]
        missing_fields = [field for field in required_fields if field not in payload]
        if missing_fields:
            raise ValueError(f"QR payload is missing required fields: {', '.join(missing_fields)}")
        
        return payload
    except BadSignature as exc:
        raise ValueError("The QR code signature is invalid or the QR code has been tampered with.") from exc
    except Exception as exc:
        raise ValueError("Failed to parse QR payload. The QR code may be corrupted or invalid.") from exc


def _parse_datetime(value):
    parsed = datetime.fromisoformat(value)
    if timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed, timezone.get_current_timezone())
    return parsed


def decode_uploaded_qr(uploaded_file):
    file_bytes = uploaded_file.read()
    image = cv2.imdecode(np.frombuffer(file_bytes, np.uint8), cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("The uploaded image could not be read. Please ensure it's a valid image file.")
    
    # Try zxing-cpp first (more reliable)
    try:
        barcode = zxingcpp.read_barcode(image)
        if barcode and barcode.text:
            uploaded_file.seek(0)
            return barcode.text.strip()
    except Exception as e:
        print(f"zxing-cpp failed: {e}")
    
    # Fallback to OpenCV QR detector
    try:
        detector = cv2.QRCodeDetector()
        payload, _, _ = detector.detectAndDecode(image)
        if payload:
            uploaded_file.seek(0)
            return payload.strip()
    except Exception as e:
        print(f"OpenCV QR detector failed: {e}")
    
    # Try with different image processing
    try:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        detector = cv2.QRCodeDetector()
        payload, _, _ = detector.detectAndDecode(gray)
        if payload:
            uploaded_file.seek(0)
            return payload.strip()
    except Exception as e:
        print(f"Grayscale QR detection failed: {e}")
    
    raise ValueError("No QR code was detected in the uploaded image. Please ensure the image contains a clear, readable QR code.")


def _send_late_arrival_email(record):
    send_smartmark_mail(
        subject=f"Late arrival recorded for {record.session.name}",
        message=(
            f"Hi {record.student.full_name},\n\n"
            f"Your attendance for {record.session.name} on {record.session.session_date} "
            f"was marked as late at {timezone.localtime(record.scan_timestamp):%H:%M}."
        ),
        recipient_list=[record.student.email],
    )
    record.late_alert_sent = True
    record.save(update_fields=["late_alert_sent"])


def _send_teacher_report(session):
    present = session.attendance_records.filter(
        status__in=[AttendanceRecord.PRESENT, AttendanceRecord.LATE]
    ).count()
    late = session.attendance_records.filter(status=AttendanceRecord.LATE).count()
    send_smartmark_mail(
        subject=f"Attendance report for {session.name}",
        message=(
            f"Session: {session.name}\n"
            f"Session code: {session.session_code}\n"
            f"Semester: {session.get_semester_display()}\n"
            f"Present or late: {present}\n"
            f"Late arrivals: {late}\n"
        ),
        recipient_list=[session.teacher.email],
    )


def mark_attendance(student, raw_payload, request_ip):
    try:
        payload = parse_qr_payload(raw_payload)
    except ValueError as exc:
        return {"success": False, "message": str(exc)}
    
    # Validate session exists and matches
    session = Session.objects.filter(
        id=payload.get("session_id"),
        session_code=payload.get("session_code"),
    ).select_related("teacher").first()

    if not session:
        return {"success": False, "message": "Invalid session: This QR code does not match any active session."}

    if session.qr_payload != raw_payload.strip():
        return {"success": False, "message": "This QR code is stale or has been replaced by a newer version. Please ask your teacher for the current QR code."}

    # Check for duplicate attendance
    if AttendanceRecord.objects.filter(session=session, student=student).exists():
        return {"success": False, "message": "Attendance has already been marked for this session."}

    # Time validation
    now = timezone.localtime()
    starts_at = session.starts_at
    expires_at = _parse_datetime(payload["expires_at"])
    late_until = _parse_datetime(payload["late_until"])

    if now < starts_at:
        return {"success": False, "message": f"Attendance is not open yet. This session starts at {starts_at:%H:%M}."}
    if now > expires_at:
        return {"success": False, "message": f"The QR code expired at {expires_at:%H:%M}. Please contact your teacher if you need to mark attendance."}
    
    # Network validation with better error messages
    expected_wifi_ip = payload.get("wifi_ip")
    if not wifi_matches(expected_wifi_ip, request_ip):
        if not expected_wifi_ip:
            return {"success": False, "message": "Network validation failed: No WiFi IP was recorded when this QR was generated."}
        if not request_ip:
            return {"success": False, "message": "Network validation failed: Could not detect your current IP address."}
        return {
            "success": False,
            "message": f"WiFi IP validation failed. Expected WiFi: {expected_wifi_ip}, your detected IP: {request_ip}. Please connect to the correct network and try again.",
        }

    # Mark attendance
    status = AttendanceRecord.LATE if now > late_until else AttendanceRecord.PRESENT
    record = AttendanceRecord.objects.create(
        session=session,
        student=student,
        status=status,
        scanned_wifi_ip=normalize_wifi_ip(request_ip),
        validation_notes=(
            "Network IP matched and QR payload validated successfully."
            if status == AttendanceRecord.PRESENT
            else "Network IP matched but arrived after the late threshold."
        ),
        qr_payload_snapshot=json.dumps(payload),
        scan_timestamp=now,
    )

    # Blockchain recording
    try:
        blockchain_result = BlockchainService().record_attendance(record)
        record.blockchain_status = blockchain_result["status"]
        record.blockchain_tx_hash = blockchain_result.get("tx_hash", "")
        record.save(update_fields=["blockchain_status", "blockchain_tx_hash"])
    except Exception as e:
        print(f"Blockchain recording failed: {e}")
        record.blockchain_status = "failed"
        record.save(update_fields=["blockchain_status"])

    # Send notifications
    if record.status == AttendanceRecord.LATE:
        _send_late_arrival_email(record)
    _send_teacher_report(session)
    
    return {
        "success": True,
        "message": f"Attendance marked successfully as {record.get_status_display().lower()}.",
        "record": record,
    }
