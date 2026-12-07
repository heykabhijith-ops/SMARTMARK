from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.home_view, name="home"),
    path("teacher/dashboard/", views.teacher_dashboard_view, name="teacher_dashboard"),
    path("student/dashboard/", views.student_dashboard_view, name="student_dashboard"),
]
