from django.urls import path

from . import views

app_name = "leave_management"

urlpatterns = [
    path("apply/", views.leave_application_view, name="apply"),
    path("teacher/", views.teacher_leave_list_view, name="teacher_list"),
    path("<int:pk>/<str:decision>/", views.review_leave_view, name="review"),
]
