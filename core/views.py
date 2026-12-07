from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .services import student_dashboard_metrics, teacher_dashboard_metrics


def home_view(request):
    if not request.user.is_authenticated:
        return redirect("accounts:login")
    if request.user.is_superuser or request.user.is_staff:
        logout(request)
        messages.info(request, "Admin access stays under /admin/. The main website opens in the teacher and student flow.")
        return redirect("accounts:login")
    if request.user.is_teacher:
        return redirect("core:teacher_dashboard")
    return redirect("core:student_dashboard")


@login_required
def teacher_dashboard_view(request):
    if not request.user.is_teacher:
        return redirect("core:student_dashboard")
    return render(
        request,
        "core/teacher_dashboard.html",
        {"metrics": teacher_dashboard_metrics(request.user)},
    )


@login_required
def student_dashboard_view(request):
    if not request.user.is_student:
        return redirect("core:teacher_dashboard")
    return render(
        request,
        "core/student_dashboard.html",
        {"metrics": student_dashboard_metrics(request.user)},
    )
