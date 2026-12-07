from django.conf import settings
from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.shortcuts import redirect, render

from accounts.models import User
from attendance.models import AttendanceRecord
from blockchain.forms import BlockchainDeployForm
from blockchain.models import BlockchainAuditLog
from blockchain.services import deploy_attendance_registry
from leave_management.models import LeaveApplication
from sessions_app.models import Session


@staff_member_required
def system_health_view(request):
    if request.method == "POST":
        deploy_form = BlockchainDeployForm(request.POST)
        if deploy_form.is_valid():
            try:
                result = deploy_attendance_registry(
                    provider_uri=deploy_form.cleaned_data["provider_uri"],
                    deployer_address=deploy_form.cleaned_data["deployer_address"],
                    private_key=deploy_form.cleaned_data["private_key"],
                    persist_config=deploy_form.cleaned_data["persist_config"],
                )
                messages.success(
                    request,
                    "Blockchain contract deployed successfully. "
                    f"Contract address: {result['contract_address']}",
                )
                return redirect("admin_system_health")
            except Exception as exc:
                messages.error(request, f"Blockchain deployment failed: {exc}")
    else:
        deploy_form = BlockchainDeployForm(
            initial={
                "provider_uri": settings.WEB3_PROVIDER_URI,
                "deployer_address": settings.GANACHE_DEFAULT_ACCOUNT,
            }
        )

    context = {
        "title": "System health",
        "user_total": User.objects.count(),
        "teacher_total": User.objects.filter(role=User.TEACHER, is_superuser=False).count(),
        "student_total": User.objects.filter(role=User.STUDENT, is_superuser=False).count(),
        "session_total": Session.objects.count(),
        "attendance_total": AttendanceRecord.objects.count(),
        "pending_leaves": LeaveApplication.objects.filter(status=LeaveApplication.PENDING).count(),
        "blockchain_total": BlockchainAuditLog.objects.count(),
        "latest_logs": BlockchainAuditLog.objects.select_related("actor")[:8],
        "latest_sessions": Session.objects.select_related("teacher")[:6],
        "admin_username": "admin",
        "admin_email": "admin@smartmark.in",
        "web3_provider": settings.WEB3_PROVIDER_URI,
        "contract_address": settings.CONTRACT_ADDRESS or "Not configured",
        "deploy_form": deploy_form,
    }
    return render(request, "admin/system_health.html", context)
