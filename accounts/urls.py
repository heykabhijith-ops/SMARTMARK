from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("login/", views.login_view, name="login"),
    path("login/send-otp/", views.login_send_otp_view, name="login_send_otp"),
    path("login/verify-otp/", views.login_verify_otp_view, name="login_verify_otp"),
    path("signup/", views.signup_view, name="signup"),
    path("signup/send-otp/", views.signup_send_otp_view, name="signup_send_otp"),
    path("signup/verify-otp/", views.signup_verify_otp_view, name="signup_verify_otp"),
    path("logout/", views.logout_view, name="logout"),
    path("profile/", views.profile_view, name="profile"),
]
