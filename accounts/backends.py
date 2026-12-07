from django.contrib.auth.backends import ModelBackend
from django.db.models import Q

from .models import User


class IDAuthenticationBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, identifier=None, role=None, **kwargs):
        login_value = identifier or username
        if not login_value or not password:
            return None

        query = User.objects.filter(
            Q(teacher_id__iexact=login_value)
            | Q(student_id__iexact=login_value)
            | Q(username__iexact=login_value)
            | Q(email__iexact=login_value)
        )
        if role in {User.TEACHER, User.STUDENT}:
            query = query.filter(role=role)
        user = query.first()
        if user and user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None
