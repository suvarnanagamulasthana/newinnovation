import os

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = "Create the first administrator or reset its password from environment variables."

    def handle(self, *args, **options):
        User = get_user_model()
        username = os.environ.get("DJANGO_SUPERUSER_USERNAME")
        password = os.environ.get("DJANGO_SUPERUSER_PASSWORD")
        reset_password = os.environ.get("DJANGO_SUPERUSER_RESET_PASSWORD")

        if reset_password:
            if not username:
                raise CommandError("Set DJANGO_SUPERUSER_USERNAME to the administrator account to reset.")
            user = User.objects.filter(username=username).first()
            if not user or not user.is_superuser:
                raise CommandError("The configured administrator account does not exist or is not an administrator.")
            try:
                validate_password(reset_password, user=user)
            except ValidationError as error:
                raise CommandError(
                    f"The configured administrator password is not strong enough: {'; '.join(error.messages)}"
                ) from error
            user.set_password(reset_password)
            user.save(update_fields=["password"])
            self.stdout.write(
                self.style.SUCCESS(
                    "Administrator password reset. Remove DJANGO_SUPERUSER_RESET_PASSWORD from the service environment."
                )
            )
            return

        if not username or not password:
            if User.objects.filter(is_superuser=True).exists():
                return
            raise CommandError("Set DJANGO_SUPERUSER_USERNAME and DJANGO_SUPERUSER_PASSWORD for initial setup.")

        user = User.objects.filter(username=username).first()
        if user:
            if not user.is_superuser:
                raise CommandError("The configured initial account exists but is not an administrator.")
            return

        try:
            validate_password(password, user=User(username=username))
        except ValidationError as error:
            raise CommandError(
                f"The configured administrator password is not strong enough: {'; '.join(error.messages)}"
            ) from error
        User.objects.create_superuser(username=username, email="", password=password)
        self.stdout.write(self.style.SUCCESS("Initial administrator created."))
