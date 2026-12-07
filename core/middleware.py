from django.shortcuts import redirect
from django.urls import reverse


class SuperuserAdminOnlyMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated and request.user.is_superuser:
            admin_index = reverse("admin:index")
            logout_url = reverse("accounts:logout")
            public_auth_paths = {
                reverse("core:home"),
                reverse("accounts:login"),
                reverse("accounts:signup"),
            }
            allowed_prefixes = (
                admin_index,
                reverse("admin:login"),
                reverse("admin:logout"),
            )
            if (
                request.path not in public_auth_paths
                and request.path not in {logout_url}
                and not request.path.startswith(allowed_prefixes)
            ):
                return redirect("admin:index")
        return self.get_response(request)
