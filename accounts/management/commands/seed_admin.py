import secrets

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Create or update the single Django admin superuser."

    def add_arguments(self, parser):
        parser.add_argument("--username", default="siteadmin")
        parser.add_argument("--email", default="admin@smartmark.local")
        parser.add_argument("--password")
        parser.add_argument("--full-name", dest="full_name", default="Site Admin")
        parser.add_argument("--phone", default="0000000000")

    def handle(self, *args, **options):
        user_model = get_user_model()
        password = options["password"] or secrets.token_urlsafe(12)
        user = user_model.objects.filter(username=options["username"]).first()
        created = user is None
        if created:
            user = user_model(username=options["username"])
        defaults = {
            "email": options["email"],
            "full_name": options["full_name"],
            "phone": options["phone"],
            "role": user_model.ADMIN,
            "is_staff": True,
            "is_superuser": True,
            "is_active": True,
        }

        for field, value in defaults.items():
            setattr(user, field, value)
        user.teacher_id = None
        user.student_id = None
        user.set_password(password)
        user.save()

        action = "Created" if created else "Updated"
        self.stdout.write(self.style.SUCCESS(f"{action} Django admin superuser '{user.username}'"))
        self.stdout.write(f"username: {user.username}")
        self.stdout.write(f"email: {user.email}")
        self.stdout.write(f"password: {password}")
