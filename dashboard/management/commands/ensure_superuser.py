import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = (
        'Create a superuser from DJANGO_SUPERUSER_USERNAME / '
        'DJANGO_SUPERUSER_PASSWORD / DJANGO_SUPERUSER_EMAIL if it does not '
        'already exist. Safe to run on every deploy.'
    )

    def handle(self, *args, **options):
        username = os.environ.get('DJANGO_SUPERUSER_USERNAME')
        password = os.environ.get('DJANGO_SUPERUSER_PASSWORD')
        email = os.environ.get('DJANGO_SUPERUSER_EMAIL', '')

        if not username or not password:
            self.stdout.write(self.style.WARNING(
                'DJANGO_SUPERUSER_USERNAME and DJANGO_SUPERUSER_PASSWORD are '
                'not set; skipping superuser creation.'
            ))
            return

        User = get_user_model()
        user, created = User.objects.get_or_create(
            username=username,
            defaults={
                'email': email,
                'is_staff': True,
                'is_superuser': True,
            },
        )

        if created:
            user.set_password(password)
            user.is_staff = True
            user.is_superuser = True
            user.save()
            self.stdout.write(self.style.SUCCESS(
                f'Created superuser "{username}".'
            ))
        else:
            self.stdout.write(
                f'Superuser "{username}" already exists; leaving it unchanged.'
            )
