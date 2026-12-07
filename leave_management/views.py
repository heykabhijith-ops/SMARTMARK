from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from core.email_utils import send_smartmark_mail

from .forms import LeaveApplicationForm
from .models import LeaveApplication


def _send_leave_submission_email(leave):
    send_smartmark_mail(
        subject=f"New leave request from {leave.student.full_name}",
        message=(
            f"Student: {leave.student.full_name} ({leave.student.login_id})\n"
            f"Title: {leave.title}\n"
            f"Dates: {leave.start_date} to {leave.end_date}\n"
            f"Reason: {leave.reason}\n\n"
            f"Review it here: {reverse('leave_management:teacher_list')}"
        ),
        recipient_list=[leave.teacher.email],
    )


def _send_leave_review_email(leave):
    send_smartmark_mail(
        subject=f"Your leave request was {leave.get_status_display().lower()}",
        message=(
            f"Hi {leave.student.full_name},\n\n"
            f"Your leave request '{leave.title}' was {leave.get_status_display().lower()} by "
            f"{leave.teacher.full_name} on {timezone.localtime(leave.reviewed_at):%Y-%m-%d %H:%M}.\n"
        ),
        recipient_list=[leave.student.email],
    )


@login_required
def leave_application_view(request):
    if not request.user.is_student:
        return redirect("core:teacher_dashboard")

    form = LeaveApplicationForm(request.POST or None, request.FILES or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        leave = form.save(commit=False)
        leave.student = request.user
        leave.save()
        _send_leave_submission_email(leave)
        messages.success(request, "Leave application submitted.")
        return redirect("leave_management:apply")

    leaves = LeaveApplication.objects.filter(student=request.user).select_related("teacher")
    return render(
        request,
        "leave_management/leave_form.html",
        {"form": form, "leaves": leaves},
    )


@login_required
def teacher_leave_list_view(request):
    if not request.user.is_teacher:
        return redirect("core:student_dashboard")
    leaves = LeaveApplication.objects.filter(teacher=request.user).select_related("student").order_by("-created_at")
    return render(
        request,
        "leave_management/teacher_leave_list.html",
        {
            "leaves": leaves,
            "pending_count": leaves.filter(status=LeaveApplication.PENDING).count(),
        },
    )


@login_required
def review_leave_view(request, pk, decision):
    if not request.user.is_teacher:
        return redirect("core:student_dashboard")
    if request.method != "POST":
        return HttpResponseBadRequest("POST request required.")
    if decision not in {"approve", "reject"}:
        return HttpResponseBadRequest("Invalid leave decision.")

    leave = get_object_or_404(LeaveApplication, pk=pk, teacher=request.user)
    leave.status = (
        LeaveApplication.APPROVED if decision == "approve" else LeaveApplication.REJECTED
    )
    leave.reviewed_at = timezone.now()
    leave.save(update_fields=["status", "reviewed_at"])
    _send_leave_review_email(leave)
    messages.success(request, f"Leave request {leave.status}.")
    return redirect("leave_management:teacher_list")
