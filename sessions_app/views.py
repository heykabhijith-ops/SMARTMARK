from io import BytesIO

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from openpyxl import Workbook
from PIL import Image
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from core.network import get_client_ip
from core.services import calculate_student_current_streak, session_history_with_counts
from blockchain.services import BlockchainService

from .forms import SessionForm
from .models import Session
from .services import refresh_session_qr, session_payload_pretty


@login_required
def session_create_view(request):
    if not request.user.is_teacher:
        return redirect("core:student_dashboard")

    form = SessionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        session = form.save(commit=False)
        session.teacher = request.user
        session.creation_ip = get_client_ip(request)
        session.wifi_ip = session.creation_ip
        session.save()
        BlockchainService().record_session_created(session)
        refresh_session_qr(session)
        messages.success(request, "Session created and QR code generated.")
        return redirect("sessions_app:detail", pk=session.pk)
    return render(
        request,
        "sessions_app/session_form.html",
        {"form": form, "detected_ip": get_client_ip(request)},
    )


@login_required
def session_list_view(request):
    if not request.user.is_teacher:
        return redirect("core:student_dashboard")
    sessions = session_history_with_counts(request.user)
    return render(request, "sessions_app/session_list.html", {"sessions": sessions})


@login_required
def session_detail_view(request, pk):
    if not request.user.is_teacher:
        return redirect("core:student_dashboard")

    session = get_object_or_404(Session, pk=pk, teacher=request.user)
    records = list(session.attendance_records.select_related("student").order_by("-scan_timestamp"))
    for record in records:
        record.current_streak = calculate_student_current_streak(record.student)
    context = {
        "session": session,
        "records": records,
        "payload_pretty": session_payload_pretty(session),
        "audit_logs": session.blockchain_logs.select_related("actor", "attendance_record"),
    }
    return render(request, "sessions_app/session_detail.html", context)


@login_required
def export_session_pdf(request, pk):
    if not request.user.is_teacher:
        return redirect("core:student_dashboard")
    session = get_object_or_404(Session, pk=pk, teacher=request.user)
    response = HttpResponse(content_type="application/pdf")
    response["Content-Disposition"] = f'attachment; filename="{session.session_code}.pdf"'

    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=A4)
    text = pdf.beginText(40, 800)
    text.textLine(f"SmartMark Attendance Report - {session.name}")
    text.textLine(f"Session code: {session.session_code}")
    text.textLine(f"Semester: {session.get_semester_display()}")
    text.textLine(f"Room: {session.room}")
    text.textLine(f"Date: {session.session_date} {session.start_time}")
    text.textLine(f"Teacher: {session.teacher.full_name}")
    text.textLine(f"Expected WiFi IP: {session.wifi_ip}")
    text.textLine(f"Creation IP: {session.creation_ip}")
    text.textLine(f"QR expiry: {session.qr_expires_at}")
    text.textLine(f"Late cutoff: {session.late_cutoff_at}")
    text.textLine("")
    for record in session.attendance_records.select_related("student").order_by("student__full_name"):
        text.textLine(
            f"{record.student.full_name} | {record.student.login_id} | {record.status.upper()} | "
            f"{record.scan_timestamp:%Y-%m-%d %H:%M}"
        )
    pdf.drawText(text)
    pdf.showPage()
    pdf.save()
    response.write(buffer.getvalue())
    return response


@login_required
def export_session_excel(request, pk):
    if not request.user.is_teacher:
        return redirect("core:student_dashboard")
    session = get_object_or_404(Session, pk=pk, teacher=request.user)
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "Attendance"
    sheet.append(
        [
            "Student Name",
            "Student ID",
            "Status",
            "Scan Time",
            "Scanned WiFi IP",
            "Blockchain Tx Hash",
        ]
    )
    for record in session.attendance_records.select_related("student").order_by("student__full_name"):
        sheet.append(
            [
                record.student.full_name,
                record.student.login_id,
                record.status,
                record.scan_timestamp.strftime("%Y-%m-%d %H:%M"),
                record.scanned_wifi_ip,
                record.blockchain_tx_hash,
            ]
        )

    metadata = workbook.create_sheet("QR Metadata")
    metadata.append(["Session code", session.session_code])
    metadata.append(["Session name", session.name])
    metadata.append(["Semester", session.get_semester_display()])
    metadata.append(["Room", session.room])
    metadata.append(["Teacher", session.teacher.full_name])
    metadata.append(["Expected WiFi IP", session.wifi_ip])
    metadata.append(["Creation IP", session.creation_ip])
    metadata.append(["QR expiry", session.qr_expires_at.isoformat()])
    metadata.append(["Late cutoff", session.late_cutoff_at.isoformat()])
    metadata.append(["Signed payload", session.qr_payload])

    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response["Content-Disposition"] = f'attachment; filename="{session.session_code}.xlsx"'
    workbook.save(response)
    return response


@login_required
def export_session_qr_jpg(request, pk):
    if not request.user.is_teacher:
        return redirect("core:student_dashboard")
    session = get_object_or_404(Session, pk=pk, teacher=request.user)
    if not session.qr_image:
        messages.error(request, "QR image is not available for this session.")
        return redirect("sessions_app:detail", pk=session.pk)

    session.qr_image.open("rb")
    image = Image.open(session.qr_image).convert("RGB")
    buffer = BytesIO()
    image.save(buffer, format="JPEG", quality=95)
    buffer.seek(0)

    response = HttpResponse(buffer.getvalue(), content_type="image/jpeg")
    response["Content-Disposition"] = f'attachment; filename="{session.session_code}.jpg"'
    return response
