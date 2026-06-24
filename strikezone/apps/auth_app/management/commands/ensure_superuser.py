from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Create or update a superuser from environment variables."

    def handle(self, *args, **options):
        username = (self._env("DJANGO_SUPERUSER_USERNAME") or "").strip()
        email = (self._env("DJANGO_SUPERUSER_EMAIL") or "").strip()
        password = self._env("DJANGO_SUPERUSER_PASSWORD") or ""

        if not username or not password:
            self.stdout.write(
                self.style.WARNING(
                    "Skipping superuser setup: DJANGO_SUPERUSER_USERNAME or DJANGO_SUPERUSER_PASSWORD is missing."
                )
            )
            return

        user_model = get_user_model()
        user, created = user_model.objects.get_or_create(
            username=username,
            defaults={
                "email": email,
                "is_staff": True,
                "is_superuser": True,
            },
        )

        changed = created is False

        if email and user.email != email:
            user.email = email
            changed = True

        if not user.is_staff:
            user.is_staff = True
            changed = True

        if not user.is_superuser:
            user.is_superuser = True
            changed = True

        user.set_password(password)
        changed = True

        if changed:
            user.save()

        action = "Created" if created else "Updated"
        self.stdout.write(self.style.SUCCESS(f"{action} superuser '{username}'"))

    @staticmethod
    def _env(name):
        from os import environ

        return environ.get(name)

