from django.urls import path

from . import views

app_name = "attendance"

urlpatterns = [
    path("scan/", views.scan_attendance_view, name="scan"),
    path("decode-upload/", views.decode_qr_upload_view, name="decode_upload"),
    path("history/", views.attendance_history_view, name="history"),
]
