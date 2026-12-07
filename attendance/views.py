from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import redirect, render

from core.network import get_client_ip

from .forms import AttendanceScanForm
from .models import AttendanceRecord
from .services import decode_uploaded_qr, mark_attendance


@login_required
def scan_attendance_view(request):
    if not request.user.is_student:
        return redirect("core:teacher_dashboard")

    form = AttendanceScanForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        qr_payload = form.cleaned_data["qr_payload"]
        if not qr_payload and form.cleaned_data.get("qr_image"):
            try:
                qr_payload = decode_uploaded_qr(form.cleaned_data["qr_image"])
            except ValueError as exc:
                messages.error(request, str(exc))
                return render(
                    request,
                    "attendance/scan.html",
                    {"form": form, "request_ip": get_client_ip(request)},
                )

        if not qr_payload:
            messages.error(request, "Provide a QR payload or upload a QR image.")
            return render(
                request,
                "attendance/scan.html",
                {"form": form, "request_ip": get_client_ip(request)},
            )
        result = mark_attendance(
            request.user,
            qr_payload,
            get_client_ip(request),
        )
        if result["success"]:
            messages.success(request, result["message"])
            return redirect("attendance:history")
        messages.error(request, result["message"])

    return render(
        request,
        "attendance/scan.html",
        {"form": form, "request_ip": get_client_ip(request)},
    )


@login_required
def attendance_history_view(request):
    if not request.user.is_student:
        return redirect("core:teacher_dashboard")
    records = list(
        AttendanceRecord.objects.filter(student=request.user)
        .select_related("session")
        .prefetch_related("blockchain_logs")
    )
    for record in records:
        logs = list(record.blockchain_logs.all())
        record.latest_blockchain_log = logs[0] if logs else None
    return render(request, "attendance/attendance_history.html", {"records": records})


@login_required
def decode_qr_upload_view(request):
    if not request.user.is_student:
        return JsonResponse({"error": "Student access only."}, status=403)
    if request.method != "POST":
        return JsonResponse({"error": "POST request required."}, status=405)

    uploaded_file = request.FILES.get("qr_image")
    if not uploaded_file:
        return JsonResponse({"error": "Upload a QR image first."}, status=400)

    try:
        qr_payload = decode_uploaded_qr(uploaded_file)
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    return JsonResponse({"qr_payload": qr_payload})
