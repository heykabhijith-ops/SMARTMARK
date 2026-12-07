from django.urls import path

from . import views

app_name = "sessions_app"

urlpatterns = [
    path("", views.session_list_view, name="list"),
    path("create/", views.session_create_view, name="create"),
    path("<int:pk>/", views.session_detail_view, name="detail"),
    path("<int:pk>/export/qr-jpg/", views.export_session_qr_jpg, name="export_qr_jpg"),
    path("<int:pk>/export/pdf/", views.export_session_pdf, name="export_pdf"),
    path("<int:pk>/export/excel/", views.export_session_excel, name="export_excel"),
]
