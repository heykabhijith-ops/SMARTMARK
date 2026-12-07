from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path
from core.admin_views import system_health_view
from accounts.views import (
    SmartMarkPasswordResetConfirmView,
    SmartMarkPasswordResetDoneView,
    SmartMarkPasswordResetView,
)

admin.site.site_header = "SmartMark Site Admin"
admin.site.site_title = "SmartMark Site Admin"
admin.site.index_title = "Superuser control center"

urlpatterns = [
    path("admin/system-health/", system_health_view, name="admin_system_health"),
    path("admin/", admin.site.urls),
    path("", include("core.urls")),
    path("accounts/", include("accounts.urls")),
    path("sessions/", include("sessions_app.urls")),
    path("attendance/", include("attendance.urls")),
    path("leave/", include("leave_management.urls")),
    path(
        "password-reset/",
        SmartMarkPasswordResetView.as_view(),
        name="password_reset",
    ),
    path(
        "password-reset/done/",
        SmartMarkPasswordResetDoneView.as_view(),
        name="password_reset_done",
    ),
    path(
        "reset/<uidb64>/<token>/",
        SmartMarkPasswordResetConfirmView.as_view(),
        name="password_reset_confirm",
    ),
    path(
        "reset/done/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="accounts/password_reset_complete.html",
        ),
        name="password_reset_complete",
    ),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
